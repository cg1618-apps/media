# Google Sheets: personal and note tabs

Last verified: 2026-12-16

## Lists, plans, follows and ratings

**`User Media List`** carries every user's list rows. `user_id`, `media_id`
and `system_id` are dropped for `username`, `media_type` and `public_id` -
both pairs are exact (`users.username` UNIQUE, `uq_media_type_public_id`), and
a human reads this tab during an environment switch. Its natural key is
`(user_id, media_id)` = `uq_user_media`, compared after both have been
resolved to local uuids. A reference that resolves to nothing skips the row
and lands in `unresolved_refs`.

`time_fin` (Paused at) is written as a **text cell**: Backup prefixes it with
an apostrophe (`TEXT_CELL_COLUMNS` in `app/utils/formatter.py`, the same
treatment release dates get), because under `USER_ENTERED` Sheets would read
`14:35` or `1:10:00` as a time of day and hand back its own rendering on the
next Pull. Pull drops one leading apostrophe if a cell still carries it
(`_text_cell_from_sheet`), and restores the value verbatim - neither clearing
rule in [R12](../../business-logic/R12-personal-tracking.md#completed-date-and-paused-at)
runs on a restore.

`is_pinged` travels as `TRUE` / `FALSE`. The column is NOT NULL, so a blank
cell - a sheet backed up before the column existed - restores as `false`.

**`Plan Next`, `Seasonal`, `Order Follow`, `User Rating` and `User Book Unit
Rating`** drop `user_id` for `username` too, for the same reason.

- A `username` that is present and names nobody skips the row and lands in
  `unresolved_refs` rather than being quietly filed under somebody else.
- Pull falls back to `_restore_owner_id` — the
  [installation owner](../google-sheets.md#the-installation-owner), and with
  none the row is skipped and counted — **only** when the header is absent
  altogether, which means a sheet written before the column existed and in
  which everything did belong to one person. The follow and the two rating tabs
  meet this only on a hand-built sheet.
- `seasonal`'s primary key **is** the `(user_id, seasonal)` pair, so the user is
  not decoration there: without it a Pull updates whichever user's row for that
  season happened to be first.
- `Order Follow`'s `importance` restores as written, coerced to `Normal` when
  blank or unknown; a sheet backed up before the column existed leaves a local
  follow's importance alone and gives a new one `Normal`.

**`Order Follow Skip`** drops `follow_id` and writes `username` and `list_id` in
its place: a follow is matched by its natural key, so its uuid may differ
between databases, and Pull finds the local follow of that order by that user.
A row whose follow is not here is skipped and reported.

**`User Rating`** carries every account's rating and expectation rows. Its
natural key is `uq_user_rating_owner` - `user_id` plus the eight owner
columns, exactly one of them set. The tier, character and identity owner ids
travel as they are; `person_id`, `studio_id` and `publisher_id` are minted per database
and are translated through their own tabs (`DERIVED_IDENTITY_PARENTS`).

**`User Book Unit Rating`** keys on `(user_id, unit_id)` =
`uq_user_book_unit`; `unit_id` travels unchanged.

**`User Highlight Group Order`** carries every account's order of the
highlight groups on an h-comic or h-game, keyed naturally as `User Media
List` is: Backup drops `system_id`, `user_id` and `media_id` and writes
`media_type`, `public_id` and `username`, and Pull resolves them back
(`resolve_user_media_list_key`) and matches on `(user_id, media_id)` =
`uq_user_highlight_group_order`. `group_order` travels as JSON text and is
normalised as the write path does; a row naming an entry of another type, an
unknown entry or an unknown user, or an order that is not a list of names, is
skipped and named in `unresolved_refs`, and an empty order is skipped.

## Rows that name a missing entry

**`Media Relation`** rows whose `from` or `to` end names no entry of that type
here are skipped and named in `unresolved_refs`
(`_missing_relation_endpoint`): both ends are foreign keys onto `media`, so
writing one would roll back every relation in the tab at its commit.

**`Character Casting`** and **`Character Casting Voice`** rows whose
`(media_type, entry_id)` names no media entry here are skipped and named in
`unresolved_refs` the same way (`_missing_cast_entry`): a cast row's pair is
`fk_casting_media` onto `media`, and a voice's is a key onto its cast row.

## Notes, marks and favourites

**An H-Comic highlight's labels travel in `fields`** (`fields.label`, a
list). A sheet backed up while the Label was free text holds it in `kind`;
Pull files that text as the row's one label and clears `kind`. Pull does not add it to the
`H-Comic Highlight Label` category - the System Option tab restores the
category - so a label the sheet's category lacks joins it on the row's next
save.

**The Note tab's owner columns** are every owner column of `note`, the five
entity columns (`studio_id`, `publisher_id`, `person_id`, `character_id`,
`identity_id`) after `series_id`.

**The Note tab carries `personal`**, after `section`, and a `public` column
at its end. In 優點, 缺點 and 優缺點, whose writer picks each row's kind
(`kind_choice`), the kind is read from `public` instead: Backup writes TRUE on
a public row of those sections and a blank everywhere else, and Pull restores
one of their rows as public only when `public` says TRUE. A sheet with no `public` column holds those sections' rows
with `personal` FALSE, and every one restores personal - reading `personal`
would publish them. Elsewhere `personal` decides. A personal row of a
mixed section restores under its author by `username`, like every Note row,
and keeps its kind; a blank cell reads false. A backup taken before the
column existed has no `personal` header, and every row it holds restores as
catalogue - the column's default, and all such a backup can hold. A personal
row is never retargeted at a local row by content: the twin match reads
catalogue rows only, on both sides, since a personal row is never minted per
database.

**`Note Mark`** carries every account's personal values on catalogue note
rows (collected, the amount collected, beaten, completion, my value, the
music and mod statuses - see [systems/notes.md](../../systems/notes.md)). Backup
drops `user_id` for `username`; `note_id` is the note's uuid and `values`
travels as JSON text. Pull resolves the name (an unknown one skips the row
and names it in `unresolved_refs`), matches on `(user_id, note_id)` =
`uq_note_mark_user_note`, and translates a `note_id` this database does not
hold through the Note tab (`DERIVED_IDENTITY_PARENTS`): a `music_status` row
by owner and list, any other row by its content twin, exactly as the Note tab
itself folds them - so a mark follows a row each database minted under its
own uuid. A cell with no non-blank value is not restored.

**`User Favorite`** carries every account's favourite quotes and memes.
Backup drops `user_id` for `username`; `quote_id` and `meme_id` are the Quote
and Meme tabs' uuids and travel unchanged. Pull resolves the name (an unknown
one skips the row and names it in `unresolved_refs`) and matches on
`(user_id, quote_id, meme_id)` - `uq_user_favorite_quote` /
`uq_user_favorite_meme`, exactly one of the two item columns set - so a
second Pull adds nothing.

## Older backups' personal values

**A backup taken before `n1o2temarks3` still Pulls its personal note
values.** Its Note tab carries them on the rows - the `status` column on the
sections whose status is personal, `fields.my_value` on 屬性&配點 - and has no
Note Mark tab. They are told apart from catalogue values by the row's section,
which is exact: on those sections that column or key only ever held the
personal value, and a current backup carries it null. Pull takes them off the
row before matching it to a local one, through `legacy_personal.py`
(`pop_legacy_note_values` in `app/services/domain/note_marks.py`), and files
them in the installation owner's mark for the row it lands on, merged with
whatever that mark already holds.

**A backup taken before `h1i2ghlights3` still Pulls its group orders.** Its
H-Comic and H-Game tabs carry `highlight_group_order`, and no `User Highlight
Group Order` tab. `legacy_personal.py` names that header for both tabs too,
and files the value as the installation owner's `user_highlight_group_order`
row; a cell that is not a list of names is named in `unresolved_refs`.

**A backup taken before `f1a2vourites3` still Pulls its favourites.** Its
Quote and Meme tabs carry `is_favorite`, and it has no User Favorite tab.
`legacy_personal.py` names that header for both tabs, and a row's value is
filed as the installation owner's favourite of the row restored - true
favours it, false or blank clears it - exactly as the opinions below.

**A backup taken before `u1r2atings3` still Pulls its opinions.** Such a sheet
carries `my_rating` (and the tier's `*_expectation`) on its Collection,
Franchise, Series, Character, Person, Studio and Publisher tabs, and
`my_rating` and `remark` on Book Unit, and has no rating tabs. Pull asks
`app/services/domain/legacy_personal.py` which of a tab's headers are these
(`legacy_personal_headers`), takes their values out of the row
(`pop_legacy_personal`), and once the row is restored files them as the
**installation owner's** `user_rating` / `user_book_unit_rating` row
(`restore_legacy_personal`). Only the headers a row carries are applied, so a
blank cell clears that value and a header the sheet never had leaves it
alone. With no installation owner the row still restores and its personal
values are skipped: they are counted into the tab's one `no installation
owner` line (`no_owner_message`), not named row by row. The header names live in that module rather than in
`pull.py` because no pipeline module may name a personal column.

**A backup taken before `e1n2tremark3` still Pulls its entity remarks.** Its
Studio, Publisher, Person, Character and Character Identity tabs carry a
`remark` header, which is not reported as unexpected. Each non-blank cell is
held aside, stashed under the row's own id once the row exists
(`stash_legacy_remark`, `app/services/domain/entity_remarks.py`), and turned
into a Remark row of that entity when the entity's Remark list is still empty
(`convert_stashed_remarks`) - after each entity tab, and again after Pull
All's tab loop. The Note tab restores the lists themselves, so either order
ends with each remark once.

## Needs Work and Resources

**`Needs Work`** is the 待補充 Needs Work marks (`needs_work`), every column
as it stands. Its four owner columns are real foreign keys onto `media` and the
three tiers, whose uuids are the same in every database, so they travel
unchanged, and the tab sits after every tab they name. One mark per owner: a
row whose `system_id` is unknown here is matched by its owner
(`DERIVED_IDENTITY_KEYS` in `pull.py`, the four owner columns, a NULL part
comparing as IS NULL), so the same owner marked on both machines is one row,
updated to the sheet's note, rather than a collision that rolls back the tab.
Like every tab, Pull inserts and updates and never deletes: a mark cleared on
one machine is still there on the other after a Pull, and is cleared there by
hand. Unlike requests, the marks are catalogue bookkeeping written by whoever
edits the catalogue, on whichever machine, so they travel with it.

**`Resources`** is the Resources page (`resource_node`), every column as it
stands. It cites nothing outside itself, so its position is free; its one
reference is its own `parent_id`, and that FK is `DEFERRABLE INITIALLY
DEFERRED`, so a child row may precede its parent on the tab and the tab's one
commit decides. What a deferred check cannot save is a row that will never be
valid, and one such row would roll back the whole page - so Pull reads the tab
once before its row loop (`_unrestorable_resource_rows` in `pull.py`) and
**skips and reports** in `unresolved_refs` every row that breaks a shape CHECK
(a group with no title or with content, an item with no content, an unknown
`kind`), whose parent is neither on the tab nor already here, or whose parent
is an item - and, transitively, every row under one of those.

## Tab names

The tab for the `anime_movies` table is named `Anime Movie` (singular), while `Movies`, `TV Shows` and `Cartoons` are plural. Derived lookups: `TAB_BY_NAME`, `TAB_NAMES`, `TAB_MODELS`, `TAB_PARSERS`, `MEDIA_TYPE_FOR_TAB` (only the twelve entry tabs).
