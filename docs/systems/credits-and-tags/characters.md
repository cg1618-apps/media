# Characters and casting

Last verified: 2026-12-16

## Character and character_casting

Four tables, and the shape is deliberate on the points recorded below.

- `character` — one fictional character, shaped like `person`: four optional
  names, `display_name_field`, `gender`, `photo_file`,
  `photo_fallback_entry_id`, `role`, the three firsts
  (`first_mention`, `first_appearance`, `first_encounter` - free text: where
  the character is first named, first shown at all, and first actually faced
  by the main character), and `mal_id` / `mal_link`
  (indexed, not unique - see [MAL](mal-import.md#mal-a-characters-link-and-a-cast-import)
  below). `role` is what the character
  is overall. While it is NULL, `fill_character_roles`
  (`app/services/domain/casting.py`) fills it with the highest-ranked
  `character_casting.role` (`CHARACTER_ROLES` order, Main first): for the
  cast's characters on every cast save, and for every character in Calculate
  All's cast sync, the net under Pull and a sheet restore.
  A set role is never overwritten, so clearing one only lasts until the next
  fill while a casting still names a role. The same sync fills a casting's
  empty role from it - see [A cast row and its original](#a-cast-row-and-its-original). `ck_character_has_a_name` requires at
  least one name. `gender` is the character vocabulary, `GENDERS` — wider
  than a person's `男` / `女` ([options.md](../../options.md)); a write outside it
  is a 422. The viewer's
  own rating of a character is a `user_rating` row, written by the
  character's Add and Modify save (`rating`) or through
  `PUT /api/me/ratings/character/{id}` from its detail page.
- `character_identity` — one of a character's **other** identities (an alter
  ego, a disguise, a civilian name): four optional names (at least one),
  `display_name_field`, `gender`, its own three firsts (never the
  character's - a disguise is usually met long after the character it hides),
  `photo_file`, `position`. The
  `character` row **is** the main identity, so names and photo are held
  once, and every identity is one character: search, tags, rating and the role
  derivation all stay the character's, and an identity has no tags, rating,
  role or MAL fields of its own. A NULL `gender` means *the same as the
  character's*, resolved on read (`display_gender`). Visibility is the
  character's. An identity's own picture is its `photo_file`, else the
  character's displayed one (`display_photo_file`); there is no per-identity
  entry fallback. Admin tabs create, edit and delete identities, always under an
  existing character. Each identity has a page of its own,
  `/identity/<public_id>/<slug>`, listing the entries it is cast on
  (`GET /api/character-identity/{ref}/entries`).
- `character_casting` — THE cast record: one character, in one entry, with
  its own optional `role` (`CHARACTER_ROLES`, or NULL - a blank role from the
  cast editor or a Sheets cell is stored as NULL), `position`, `photo_file`
  and `remark`. No `media_credit` row with `role="seiyuu"` exists anywhere;
  an entry's seiyuu list is derived entirely by walking its castings' voices.
  A cast row may name one of its character's identities (`identity_id`; NULL is
  the main identity), and **one character may be cast once per identity per
  entry**: Shinichi and Conan are two rows in one entry, each with its own role,
  photo, credited name, remark and seiyuu list. The identity must be the row's character's own
  (`fk_casting_identity`, and a 422 before the database). A row's displayed
  photo (`display_photo_file`) falls back **row, then its identity, then
  `character.photo_file`**, the focus travelling with whichever won; the row's
  own `photo_file` stays what was saved, null when it has none. A row's
  **credited name** (`credited_name`) is what that one entry calls the
  character - "AAA" in season 1 - and is free text, NULL for none. The cast
  slip shows it as the row's name, the identity's (else the character's) own
  name beneath it; the character and identity pages show it as "as AAA" on
  that appearance. A row's **remark** is free text about the character in
  that entry, apart from each voice's remark: the cast slip shows it on a
  line of its own under the row's names, and the character, identity and
  seiyuu pages show it on that appearance's card (`casting_remark` on the
  seiyuu payload, beside `voice_remark`). Character search (`GET /api/character/?name=`) does not
  match it: the search reads the character's own four names, and a credited
  name lives on a casting whose entry the viewer may not be allowed to see.
  `fill_character_roles` still reads every casting of the character, identity
  rows included - they are one character.
- `character_casting_voice` — one seiyuu voicing one casting, with a
  `position` and a free-text `remark` saying which voice it is (`child`,
  `ep 13-`). A character may have several seiyuu in one entry, and one seiyuu
  voicing several characters is one person on several castings.
  `uq_casting_voice` keeps a person to one voice per casting. The row repeats
  its casting's `media_type` and `entry_id`, held equal by the composite FK
  `fk_casting_voice_casting`, so "which entries does this person voice in"
  reads this one table - as `credit_count`, person `/entries`, the
  shared-record visibility rule and the photo fallback all do - and so
  `ck_casting_voice_scope` can be a CHECK.

No owning franchise, no `language` column, the name `character_casting`, no
unique constraint on character names (so `POST /api/character` and a cast's
new character are plain creates) and a seiyuu delete that never deletes a
casting are decisions, recorded with their rejected alternatives in
[2026-09-05-casting-is-the-only-cast-record.md](../../notes/decisions/2026-09-05-casting-is-the-only-cast-record.md);
the constraints are in [data-model/characters.md](../../data-model/characters.md#character).

### Character tags

A character carries two tag lists, `appearance` and `trait`
(`CHARACTER_TAG_FIELDS` in `credit_roles.py`), drawn from the `system_option`
categories `Character Appearance` and `Character Trait` and stored in
`character_tag`. They are **not** `TagField`s: `TAG_FIELDS` is keyed by entry
media types, and `gated_tag_categories`, `extract_system_options` and the
entry tabs' sheet columns all walk it. A character belongs to no media type,
so each list is one vocabulary for every character — no gated distinction, no
scopes, and no category hidden from a narrow session.

The service is `app/services/domain/character_tags.py`, the character-side
twin of `replace_tags` / `tag_values`:

- `replace_character_tags(db, character_id, field, values)` — a whole-set
  replace for one field. Values are trimmed, blanks dropped and duplicates
  (by `normalize_name`) folded onto the first; each resolves through
  `resolve_option`, so it lands on an existing value by normalized name and
  **creates** one that is missing, as entry tags do.
- `character_tag_values(db, ids)` — `{character_id: {field: [value, ...]}}`
  in stored order, an empty list for a field with none, in **one query**
  however many characters: the list endpoint and Backup read a whole table.
- `merge_character_tags(db, keep_id, drop_id)` — the survivor of a merge gets
  the union per field: its own values first, then the loser's it lacked.

The router pops both lists out of a write before the columns are set
(`pop_character_tags`; `pop_patch_tags` for a `PATCH`, whose body no schema
checked), because `_patching.apply_column_patch` silently ignores a key that is
not a column. `null` or absent leaves a list as it is; a list replaces it.

**Visibility.** A `character_tag` row is not a connection in
`shared_visibility.py`: a value used only by characters has no connection at
all and stays visible to everyone, which is right for an ungated vocabulary.

**Sheets.** The Character tab (`SheetTab.character_tags`) carries one
comma-joined cell per field, headed `appearance` and `trait`, after the plain
columns. Pull reads them from the raw row once the character exists: a present
but empty cell clears the list, and a sheet without the header leaves it as it
is. `System Options` restores before `Character`, so the cells resolve onto
the restored values; `uq_system_option_value_normalised` cannot collide with a
value `resolve_option` created, because the Character cells were written from
the stored spelling and `System Options` matches on `(category, value)`,
ignoring case and surrounding spaces as the index does.

Deferred, deliberately, past this shape: a `language` column / dub casts and a
`field_group` gating cast per role.

### Identities

- **Deleting an identity folds its cast rows into the main identity**; it never
  deletes cast history (`fold_into_main`, `app/services/domain/character_identities.py`).
  A row in an entry where the main identity has no row keeps everything and its
  `identity_id` becomes NULL. Where the main identity already has a row there,
  the identity's row is absorbed into it - the main row's blanks filled from it
  and the seiyuu it lacked appended (`absorb_casting`, the same helper merge
  uses) - and then deleted. The delete takes the cast-row count the confirmation
  showed and answers 409 when it has moved.
- **Character merge carries identities.** The loser's identities are re-parented
  onto the survivor, after the survivor's own, and their cast rows move with
  them. Castings are matched per identity: only two rows of the *same* identity
  in one entry are folded together, so a main row meets a main row and an
  identity row is never matched against the survivor's.
- **MAL never writes an identity.** The cast import matches and creates
  characters only and writes `identity_id = NULL`; a MAL character already cast
  under its main identity is "already held", and identity rows are never touched.
- **Copying a cast from a franchise sibling** carries `identity_id` verbatim - an
  identity belongs to the global character, so its id is valid in any entry. The
  editor's "already held" check keys on `(character_id, identity_id)`.

## A cast row and its original

A cast row's **original** is the record it casts: the identity it names, else
the character. Its role is always the character's, since an identity has
none. A **remark travels one way only, from a cast row up to its original**:
the original's Remark list - its `remark` note rows (see [Remarks on an
entity](images-and-remarks.md#remarks-on-an-entity)) - is never copied onto a cast row, by any of
the three paths below, because a row's remark says something about that one
appearance. Seiyuu are not
held on a character or an identity - a seiyuu belongs to a performance - so the
**original seiyuu** are read from the same character and identity's cast rows
on other voiced entries: the voice list used most often, ties to the oldest
row. A row with no voices does not vote. The original's photo is never copied
into a cast row, because a row with no photo of its own already shows it
(`display_photo_file`); a copied key would also freeze a picture the original
may later change. The cast editor shows it instead: the cast read and
`POST /api/casting/originals` both carry the row's `fallback_photo_file`, which
the editor draws dimmed in an empty photo cell and never saves. All of it lives in `app/services/domain/casting_sync.py`.

Three ways the two are brought together:

- **Sync from original** (cast editor, one row or **Sync all from original**)
  replaces the row's role and seiyuu with the original's, through
  `POST /api/casting/originals`, and clears the row's own photo. The row's
  remark and credited name are left as they are. A value the
  original does not have leaves the row's alone. It changes the form; Save
  writes it. The entry being edited never votes for its own seiyuu.
- **Sync from cast** (character page) replaces the original's role and photo
  with one chosen cast row's, through
  `POST /api/character/{system_id}/sync-from-cast`, and **adds** the row's
  remark to the original's Remark list, written as the admin syncing - never
  twice: a row with the same trimmed text already there is not added again.
  A value the row does not hold leaves the original's alone.
- **Sync Cast** (System page, and a step of Calculate All, `run_sync_cast`)
  fills what [R11](../../business-logic/R11-people-characters-credits.md#sync-cast-calculate-all-what-it-fills)
  lists, originals first (`fill_character_roles` for the role; a remark
  counted as `character_remark` / `identity_remark`), then the cast rows - an
  identity's rows fill the identity, the main identity's fill the character.
  Cast credited names are not filled either. Because the originals fill
  first, one run converges and a second changes nothing.
