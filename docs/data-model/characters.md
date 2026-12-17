# Data model: characters

Last verified: 2026-12-16

## `character`

One fictional character, shared across every entry they appear in (a Tier 3
entity, paired with `character_casting`). Model: `Character`
(`app/models/character.py`). Shaped like `person` deliberately,
with one intentional deviation - see the constraints note below.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `public_id` | Integer | no | `character_public_id_seq` | The short id in the detail-page URL - see **Public id** under [Conventions](../data-model.md#conventions-shared-by-every-table) |
| `name_en` | String | yes | | Indexed |
| `name_cn` | String | yes | | |
| `name_jp` | String | yes | | |
| `name_alt` | String | yes | | |
| `display_name_field` | String | yes | | `en` / `cn` / `jp` / `alt`, or NULL for the fallback chain. NULL becomes `cn` on save and in Calculate All while `name_cn` is filled ([R05](../business-logic/R05-names-shown.md#which-name-a-person-studio-publisher-or-character-shows)) |
| `gender` | String | yes | | GENDERS (`男` / `女` / `中性/無性` / `雙性混和` / `其他`), or NULL for not set - wider than `person.gender`, which is `男` / `女` only |
| `photo_file` | String | yes | | Storage key under `static/covers/`, `character/<system_id>.jpg`; the canonical portrait. A casting may override it with its own `photo_file` for how the character looked in that entry. Filled from MAL's character picture for a character with a `mal_id` — see [external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-character--map_tenrai_to_character_data) |
| `photo_focus` | String | yes | | `photo_file`'s focal point and zoom, `"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`); NULL centres it. Reset to NULL when the photo changes — see [image focal points](images.md#image-focal-points) |
| `role` | String | yes | | Optional: one of `CHARACTER_ROLES`, or NULL - what the character is to their story overall. While NULL it is filled from the highest-ranked `character_casting.role` (`CHARACTER_ROLES` order) on each cast save and by Calculate All; a set value is never overwritten |
| `photo_fallback_entry_id` | UUID | yes | | A `media.system_id` whose picture stands in when `photo_file` is NULL; must be an entry the character is cast on. No FK, like `franchise.cover_entry_id`: a stale id falls through to the automatic choice ([systems/credits-and-tags/images-and-remarks.md](../systems/credits-and-tags/images-and-remarks.md#photo-fallback)). |
| `first_mention` | Text | yes | | Free text, the work's own notation (`第1卷 第13章`, `1-13`, `S1 ep 8`): where the character is first talked about or named, before being seen |
| `first_appearance` | Text | yes | | Free text: where the character is first shown at all, even a glimpse with no real part yet |
| `first_encounter` | Text | yes | | Free text: where the main character first actually faces them — meets, talks, fights — whether or not the name is known by then |
| `mal_id` | Integer | yes | | MAL character id. Indexed (`ix_character_mal_id`), **not unique**, like `person.mal_id`: a duplicate is fixed by merge, not refused. Derived from `mal_link` by `extract_mal_id_character` on every write. The key the MAL cast import matches a character on, and the key the character is filled from MAL on |
| `mal_link` | String | yes | | `myanimelist.net/character/<id>/<slug>` |
| `anilist_link` | String | yes | | `anilist.co/character/<id>/<slug>`, entered by hand beside `mal_link`. Stored as typed: no id is derived from it, no Fill or autofill reads it, and nothing calls AniList for it |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraint: `ck_character_has_a_name` CHECK `num_nonnulls(name_en, name_cn,
name_jp, name_alt) >= 1`. **Deliberately no unique constraint on the name
columns**, as on `person`, `studio` and `publisher`: character names recur
across unrelated works - "Yuki" and "Ichika" - and a character has no owning
franchise to scope a uniqueness rule to, so any such constraint here would
refuse legitimate rows.
Duplicates are instead caught by the name-match search the cast editor's
character combobox runs (listing existing matches together with the entries
they already appear in) and fixed afterwards by `POST
/api/character/{id}/merge`. This is why `POST /api/character`, and the
new character a cast save creates, are **plain creates** that never match a
name: unlike a person typed into a credit field, which `resolve_person`
safely matches by normalized name because two spellings of one director
really are one human, resolving a character against an existing row by name
would silently fuse the "Yuki" of one work with the unrelated "Yuki" of
another - a collision accepted as normal instead.

A character's **appearance** and **trait** tags are not columns: they are rows
in [`character_tag`](#character_tag), surfaced on every character response as
the `appearance` and `trait` lists.

## `character_tag`

One `system_option` value attached to one character - `media_tag`'s twin, in
a table of its own because `media_tag.media_id` is a real FK up to `media` and
a character is not an entry. Model: `CharacterTag`
(`app/models/character.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 (server default `gen_random_uuid()` too) | PK, indexed |
| `character_id` | UUID | no | | FK `character.system_id` ON DELETE CASCADE |
| `field` | String | no | | One of `CHARACTER_TAG_FIELD_KEYS`: `appearance` (category `Character Appearance`) or `trait` (category `Character Trait`) |
| `option_id` | UUID | no | | FK `system_option.system_id` ON DELETE CASCADE, indexed |
| `position` | Integer | no | `0` (server default too) | Order within the field |
| `created_at` | DateTime | yes | now | |

Constraints: `uq_character_tag_row` UNIQUE (`character_id`, `field`,
`option_id`); index `ix_character_tag_character` (`character_id`). Both FKs
cascade: deleting a character takes its tags, and deleting a vocabulary value
takes it off every character. A tag is **not** a connection in shared-record
visibility, so a value used only by characters stays visible to everyone
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)).

## `character_identity`

One of a character's **other** identities - an alter ego, a disguise, a civilian
name (Kudo Shinichi and Edogawa Conan are one character). Model:
`CharacterIdentity` (`app/models/character.py`). The `character` row **is** the
main identity; only the others are rows here, so a name or photo is never
held twice.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed |
| `public_id` | Integer | no | `nextval('character_identity_public_id_seq')` | The short id in `/identity/<public_id>/<slug>`, declared as `character.public_id` is: its own sequence, which the model names and the DEFAULT draws from, so a raw INSERT gets one too. Travels in the `Character Identity` sheet tab |
| `character_id` | UUID | no | | FK `character.system_id` ON DELETE CASCADE, indexed. Fixed once created: no route moves an identity to another character |
| `name_en` / `name_cn` / `name_jp` / `name_alt` | String | yes | | At least one is required |
| `display_name_field` | String | yes | | `en` / `cn` / `jp` / `alt`, or NULL for the fallback chain - the same resolution, and the same NULL-to-`cn` rule, as `character.display_name_field` |
| `gender` | String | yes | | GENDERS, or NULL meaning **the same as the character's**. Resolved on read (`display_gender` = `gender` or the character's), never copied, so editing the character's gender moves every identity that inherits it |
| `first_mention` / `first_appearance` / `first_encounter` | Text | yes | | As on `character`, and the identity's own: NULL means unrecorded, never the character's |
| `photo_file` | String | yes | | Storage key under `static/covers/`, `character-identity/<system_id>.jpg` (hyphenated, like the owner type). NULL shows the character's displayed picture |
| `photo_focus` | String | yes | | `photo_file`'s focal point and zoom, `"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`); NULL centres it. Reset when the photo changes - see [image focal points](images.md#image-focal-points) |
| `position` | Integer | no | `0` (server default too) | Order on the character page and in `CharacterResponse.identities`. A create takes the character's highest position plus one |
| `created_at` / `updated_at` | DateTime | yes | now | |

An identity has a page of its own, `/identity/<public_id>/<slug>`, and its
character's page lists it among the character's identities. **No tags,
rating, role or MAL fields**: those are the character's, and every identity is
that one character. Names are not unique, matching `character`.

Constraints:

- `ck_character_identity_has_a_name` CHECK `num_nonnulls(name_en, name_cn,
  name_jp, name_alt) >= 1`. Mirrored in `IdentityWrite`
  (`app/schemas/character.py`) so a nameless identity is a 422, not a 500.
- `uq_character_identity_owner` UNIQUE (`system_id`, `character_id`) -
  redundant as a key, since `system_id` alone is unique, but it is what
  `character_casting.fk_casting_identity` references.
- `uq_character_identity_public_id` UNIQUE (`public_id`) **DEFERRABLE
  INITIALLY DEFERRED**, for the reason every `public_id` constraint is (see
  **Public id** under [Conventions](../data-model.md#conventions-shared-by-every-table)): a
  Pull may permute ids across rows inside one transaction.

Relationship: `Character.identities`, ordered by `position`, cascade `all,
delete-orphan`, `passive_deletes=True`. **Visibility is the character's**: an
identity is visible exactly when its character passes shared-record visibility;
there is no separate rule ([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)).

## `character_casting`

One character, in one entry. Model: `CharacterCasting`
(`app/models/character.py`). THE cast record - there is no second one; no
`media_credit` row with `role="seiyuu"` ever exists, because a seiyuu reaches
an anime through the character they voice, and deriving the entry's seiyuu
list from these rows and their voices is what keeps "who is in this anime" to
a single answer. Who voices the character is not a column here:
it is the [`character_casting_voice`](#character_casting_voice) rows beneath
the casting, because one character may have several seiyuu in one entry.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `character_id` | UUID | no | | FK `character.system_id` **ON DELETE CASCADE**, indexed |
| `media_type` | String | no | | Hyphenated key: one of `CASTING_MEDIA_TYPES` (`anime`, `anime-movie`, `manga`, `book`, `h-comic`, `hentai`, `game`) |
| `identity_id` | UUID | yes | | NULL is the **main identity** (the character itself); otherwise one of *this character's* [`character_identity`](#character_identity) rows, enforced by `fk_casting_identity`. Indexed |
| `entry_id` | UUID | no | | With `media_type`, a composite FK onto `media` (`fk_casting_media`, below) |
| `role` | String | yes | | Optional: one of `CHARACTER_ROLES` (`Main`, `Core`, `Important Supporting`, `Supporting`, `Other`), or NULL for no role recorded - what the character is in this entry. A blank value from the API or a Sheets cell is stored as NULL. Fills a NULL `character.role`; never written from it |
| `position` | Integer | no | `0` (server default too) | Display / drag-reorder order |
| `photo_file` | String | yes | | Storage key: this character as she appears in this entry, usually a library image (`library/<checksum>.jpg`) set through the cast editor's picker. NULL stays NULL in the row; readers display the row's identity's `photo_file` when it names one with a photo, then `character.photo_file` (the cast response's `display_photo_file`, resolved at read time). Not an attachment - castings are re-inserted on every cast save, so their ids cannot own one - so the image library reads this column itself when it asks whether an image is in use. |
| `photo_focus` | String | yes | | `photo_file`'s focal point and zoom, `"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`); NULL centres it. Written by the cast save with the photo. Displayed with the photo: a casting with no `photo_file` is shown with the focus of the identity's or character's photo that stands in for it (`display_photo_focus`). A forced image delete that NULLs `photo_file` NULLs this too |
| `credited_name` | String | yes | | The name the character goes by in **this** entry, when it is not its own (or its identity's) - free text. NULL is no override; the cast save trims it and stores a blank one as NULL. Readers show it as the row's name, with the identity's or character's own name beneath it, and as "as …" on the character's and the identity's appearances. Written only by the cast editor's save: Calculate's cast sync, MAL cast import and Sync from original never write it. Character merge and identity fold carry it with the casting, and a casting absorbed into another fills a blank one |
| `remark` | Text | yes | | |
| `created_at` | DateTime | yes | now | No `updated_at` |

Constraints and indexes:

- `uq_character_casting` UNIQUE (`character_id`, `identity_id`, `media_type`,
  `entry_id`) **NULLS NOT DISTINCT** - one casting per character *per identity*
  per entry (casting is per-entry with no default/override split,
  so a recast is a second row, not a resolution rule). One character may
  therefore be cast twice in an entry, once per identity, each row with its own
  role, photo, credited name, remark and seiyuu. `identity_id` is nullable,
  and without NULLS NOT DISTINCT two main-identity rows (both NULL) would
  never collide, so the main identity could be cast any number of times in one
  entry.
- `fk_casting_identity` FOREIGN KEY (`identity_id`, `character_id`) ->
  `character_identity` (`system_id`, `character_id`), backed by
  `uq_character_identity_owner`: an identity must belong to the row's own
  character. A NULL `identity_id` is not checked (MATCH SIMPLE). It is
  **DEFERRABLE INITIALLY DEFERRED** with no `ON UPDATE` action and the default
  `ON DELETE NO ACTION`, so character merge can move an identity and its cast
  rows to the survivor in one flush and only the end state is checked, at
  COMMIT; and deleting an identity before folding its rows fails loudly rather
  than cascading cast history away.
- `uq_character_casting_entry` UNIQUE (`system_id`, `media_type`,
  `entry_id`) - redundant as a key, since `system_id` alone is unique, but it
  is what `character_casting_voice`'s composite FK references.
- `ix_character_casting_entry` (`media_type`, `entry_id`) - the cast-list
  query.
- `fk_casting_media` FOREIGN KEY (`entry_id`, `media_type`) -> `media`
  (`system_id`, `media_type`) **ON DELETE CASCADE**, the shape
  `fk_media_relation_from` has: whatever path deletes a media entry (Delete,
  Clean Orphans) deletes its cast rows, and their voices go with them by
  `fk_casting_voice_casting`. The character and the seiyuu are kept.

`character_id` is `ON DELETE CASCADE`: deleting the character genuinely
removes their castings (identity rows included), and `POST /api/character/{id}/merge` (repoint then
delete the loser) is the fix when a delete would otherwise lose casting
history for a duplicate. Deleting a *person* never removes a casting - see
`character_casting_voice` below.

## `character_casting_voice`

One seiyuu voicing one casting. Model: `CharacterCastingVoice`
(`app/models/character.py`). A casting has zero or more of these, in
`position` order - a child and an adult voice, a recast mid-season - and one
seiyuu voicing several characters in an entry is simply one person on several
castings.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `casting_id` | UUID | no | | The casting this voice belongs to, indexed. Part of the composite FK below |
| `media_type` | String | no | | The casting's `media_type`, repeated; held equal by the composite FK |
| `entry_id` | UUID | no | | The casting's `entry_id`, repeated; held equal by the composite FK |
| `person_id` | UUID | no | | FK `person.system_id` **ON DELETE CASCADE**, indexed |
| `position` | Integer | no | `0` (server default too) | Order among the casting's voices |
| `remark` | Text | yes | | What tells this voice apart from the casting's others - `child`, `ep 13-`, `drama CD`. Free text |
| `created_at` | DateTime | yes | now | No `updated_at` |

Constraints and indexes:

- `fk_casting_voice_casting` FOREIGN KEY (`casting_id`, `media_type`,
  `entry_id`) → `character_casting` (`system_id`, `media_type`, `entry_id`),
  **ON DELETE CASCADE ON UPDATE CASCADE** - a voice goes with its casting, and
  its `media_type` / `entry_id` can never disagree with the casting's.
  `media_type` and `entry_id` are repeated here so that the seiyuu-in-entry
  question (which entries a person voices in, and may this viewer see them)
  reads this one table, as `media_credit` answers it for every other role,
  and so that the voice scope can be a CHECK.
- `uq_casting_voice` UNIQUE (`casting_id`, `person_id`) - one person voices a
  casting at most once.
- `ck_casting_voice_scope` CHECK `media_type IN ('anime', 'anime-movie',
  'hentai', 'game')` - characters reach every type in `CASTING_MEDIA_TYPES`,
  but a seiyuu may only be attached on the four types with voice acting. Enforced
  in the database, not just in `app/services/domain/casting.py`, because the
  Fill pipeline and any future migration write these rows without going
  through the API.
- `ix_character_casting_voice_entry` (`media_type`, `entry_id`) - one
  entry's voices, read with its cast list.

**`person_id` is `ON DELETE CASCADE`, like `media_credit.person_id`.**
A voice row *is* the person's link to the work, as a credit is,
and dies with them; the casting above it is the *character's* link to the
work and stays, keeping whatever other voices it has. Deleting a seiyuu
un-voices the character; it never removes the character from the entry's
cast. `POST /api/person/{id}/merge` repoints voice rows onto the survivor, so
merging a duplicate loses none.

`person_role.role` carries no database enum or CHECK, so a new
`PERSON_ROLES` value such as `seiyuu` or `cosplayer` needs no migration - see
[options.md](../options.md) and
[systems/credits-and-tags.md](../systems/credits-and-tags.md).
