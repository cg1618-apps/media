# MAL: a character's link, and a cast import

Last verified: 2026-12-16

**A character's MAL link.** `character.mal_link` is the character's
`myanimelist.net/character/<id>` page, and `character.mal_id` is derived from
it (`extract_mal_id_character`) on every `POST`, `PUT` and `PATCH` that
carries one. On `POST /api/character` and `POST /api/character/{id}/autofill`
(Autofill & update, and the Modify tab's Save & Replace) a character with a
`mal_id` is filled from Tenrai's `GET /characters/{id}/full`
(`autofill_character_from_mal`), **fill-only**: a blank `name_en` (MAL's name
in western order, "Elric, Edward" → "Edward Elric"), a blank `name_jp`
(`name_kanji`, spaces removed: `安曇 美姫` → `安曇美姫`), a blank `name_alt` (the nicknames, comma-joined), and the
portrait under `character/<system_id>.jpg` when `cover_needs_download` says
so. `about` is dropped. `PUT` and `PATCH` re-derive `mal_id` but never
fetch. A failure is swallowed, and the autofill route answers it in
`autofill_warnings`. There is no name-collision check, unlike the
person autofill: [character names are not unique](../../notes/decisions/2026-09-05-casting-is-the-only-cast-record.md).

**Merging fills blanks.** Every merge - character, person, studio,
publisher - ends in `finish_merge` (`app/services/domain/merge_fill.py`):
once the links are repointed, the loser is deleted and every column the
survivor leaves blank (`NULL` or whitespace) is filled from the loser's. A
column the survivor holds is never overwritten - it is the record the admin
chose to keep - and the ids and timestamps are never copied.

- **Ratings move with the record.** Before the loser is deleted, each
  account's `user_rating` row for it moves to the survivor when that account
  has none there; an account that rated both keeps its rating of the
  survivor (`merge_user_ratings`, `app/services/domain/user_rating.py`).

- **The picture travels whole.** A photo or logo is taken only when the
  survivor has none, and its focus comes with it, since a focus describes one
  picture. A downloaded one is stored under the loser's id
  (`<owner_type>/<loser_id>.jpg`) and `/api/covers/` checks visibility through
  the owner that id names, so it is renamed onto the survivor's own key after
  the commit - with any backfilled `image` row naming it - rather than shared.
  An upload (`library/...`) belongs to no owner and is simply shared. The
  loser's image attachments move to the survivor.
- **A casting both hold fills too.** When both characters are cast in one
  entry under the same identity, the survivor's casting keeps its own values and
  fills a blank role, credited name, remark, or photo with its focus, from the loser's (see
  [Identities](characters.md#identities)).
- **The loser goes before the fill.** It is deleted and flushed first; its
  columns stay readable until the commit. Names are not unique, so filled
  names that equal another record's are no clash: Find Duplicates lists the
  pair.
- **Notes move with the record.** Before the loser is deleted, its notes -
  its Remark and Resources rows and every account's personal notes - move onto the
  survivor, after the survivor's own rows in each section
  (`move_entity_notes`, `app/services/domain/entity_remarks.py`).

**Importing a cast.** `POST /api/casting/mal` (`manage.catalog`,
`app/services/domain/mal_cast.py`) takes `{media_type, mal_link,
character_ids, main_only}`. `mal_link` is the entry's own MAL page: `/anime/<id>` for anime, anime-movie and hentai, read
through Tenrai's `GET /anime/{id}/characters`; `/manga/<id>` for manga, book
and h-comic, through `GET /manga/{id}/characters`. A game is a 422: it is
voiced, but MAL has no game records, and the editor offers no import on it. **It writes nothing.** It returns `{cast, new_characters, new_people, warnings}`, where `cast` rows have
the shape `GET /api/casting/{media_type}/{entry_id}` returns, in MAL's order,
and `new_characters` / `new_people` count the rows and voices marked new.
`character_ids` (optional, default empty) is every character the editor's
form holds, saved or not. `main_only` (optional, default false) keeps only
the characters MAL calls Main, and drops the rest before anything is matched,
so a side character and their seiyuu are not returned - the
editor's **Import main cast from MAL**.

- **A character is matched by `character.mal_id` first**, and never by name
  across the database (character names are not unique:
  [decision](../../notes/decisions/2026-09-05-casting-is-the-only-cast-record.md)), only among the characters the caller can
  see (`apply_shared_visibility`) - reusing a hidden one would put its name in
  the caller's form.
- **Within this cast, a character with no `mal_id` is matched by name.** A
  MAL row no `mal_id` matches is compared with the `character_ids` characters
  the caller can see that have no `mal_id`, so a character added to the cast
  by hand is not minted a second time. Names compare through
  `normalize_name` (width, case and spacing ignored) against `name_en`,
  `name_cn`, `name_jp` and each comma-separated `name_alt`; the MAL side
  answers to its western-order name, MAL's own "Last, First", and that order
  without the comma. Exactly one match is reused and the row carries its id,
  so the editor skips it as already held; it is not given the MAL id. Two or
  more matches are not guessed between: the row is dropped and named in
  `warnings`. A held character with a `mal_id` - another one - is never
  matched by name, and nor is any character outside `character_ids`.
- **An unmatched character comes back marked new**: `character_id` null and
  a `new_character` holding `name_en`, `mal_id`, `mal_link`, MAL's portrait
  URL and the key `mal:<id>`. The save that writes the cast creates it, after
  asking Quick create or Fill in details; a duplicate this produces is folded
  by merge.
- **Only MAL's Main characters are Main; every other row is Other.** MAL's
  Supporting means "not Main", so it is not carried as Supporting - which
  side characters earn Core, Important Supporting or Supporting is set by hand.
- **Only Japanese voice actors are taken.** MAL lists every dub; a casting
  records the original cast. Manga, book and h-comic rows carry no voices.
- **A seiyuu is matched by `person.mal_id`, then by name** (`find_person`).
  A person found who already holds the `seiyuu` role on this media type is
  returned by id; anyone else - a person not found, or found without the
  role - comes back as the voice's `new_person` (`{name, mal_id, mal_link}`).
  The save finds that person by MAL id, then by name, or creates them,
  gives them the `seiyuu` role scoped to the media type, and a found person
  without a `mal_id` takes MAL's (and its `mal_link` when blank). A name that
  matches more than one person (`AmbiguousNameError`) becomes a `warnings`
  entry and that voice is skipped. One person is kept once per row
  (`uq_casting_voice`).
- **Nothing is committed here.** The editor appends the rows to its form,
  skipping characters it already holds, and the media entry's save writes
  them - creating what they mark new - the same rule as the franchise import
  ("Import cast from…").
- **A new character's portrait downloads after the save's response**
  (`download_new_portraits`, a FastAPI background task). The save sets its
  `photo_file` to the key the download will write; if the download fails, that
  key names a missing own download, which `cover_needs_download` treats as
  needing one, so the character's next MAL fill repairs it.
- Errors: 422 for an unknown media type or a link of the wrong kind, 502 when
  Tenrai answers with no cast. The calls share the one Tenrai rate-limit
  budget ([external-sources/tenrai.md](../../external-sources/tenrai.md)).

**Removing characters nobody is cast as.** An import marks a character new
for every name on MAL's cast list it does not find, and the save creates
only those still in the cast, so a row removed before the save creates
nothing. A character unlinked from a saved cast, or one cast only on a media
entry since deleted, is left with zero castings. The System page's **Remove
Uncast Characters** sweeps them up
(`app/services/domain/uncast_characters.py`):

- `GET /api/data-control/check/uncast-characters` lists every character with
  no `character_casting` row, sorted by display name, each with
  `identity_count`, `identities` (their names, which Remove Selected's
  confirmation lists) and `has_photo`. It is read-only.
- `POST /api/data-control/calculate/remove-uncast-characters`
  `{system_ids}` deletes the listed characters **that are still uncast**. A
  character cast since the list was drawn is skipped and counted in
  `skipped_count`, never deleted. The list is required and names exactly what
  is removed, as `clean/apply` does.
- **The character is what gets swept, never an identity on its own.** An
  identity with no casting may still belong to a character who is cast
  elsewhere. A removed character's identities do go with it, because
  `character_identity.character_id` cascades.
- **Images go with their owners** (`image_release.release_owner_images`,
  which person, character, identity, studio and publisher delete also use). For the character and each of
  its identities, every image attachment is removed. An uploaded image stays
  in the library. A downloaded one is deleted with its file. The owner's own
  download, `character/<id>.jpg` or `character-identity/<id>.jpg`, is also
  deleted. Every file is kept while anything else names it - another record's
  image column, an attachment, a cast photo (`image_usage.file_in_use`).
  Files are deleted only after the commit.
- Each removed character is recorded in Data History (`deleted_record`, type
  `Character`); its identities go with it unrecorded.
- Both routes are gated on `manage.pipelines`, as is the rest of
  `/api/data-control`. Removal writes a `Calculate` / `Remove Uncast
  Characters` log row with `rows_deleted`.
