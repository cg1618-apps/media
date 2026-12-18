# Entity components: cast

Last verified: 2026-12-16

| Component | What it is |
|---|---|
| `forms/CastEditor.jsx` | The cast table of the Add and Modify forms - see [CastEditor](#casteditor) |
| `forms/IdentityRibbon.jsx` | A character's other identities as a row of chips, minus `excludeId`, in `position` order, under `title`. With `onOpen` each chip is a button (the identity editor's "Other identities of the character"); without it, plain (the character editor's "Identities of this character"). Draws nothing when there is nothing to list |
| `lib/castSave.js` | A cast as a save sends it - see [lib/castSave.js](#libcastsavejs) |
| `lib/castOrder.js` | The one order a cast is shown in, and the identity-row rules - see [lib/castOrder.js](#libcastorderjs) |
| `info/CastSection.jsx` | The read-only **Cast** slip of a detail page - see [CastSection](#castsection) |
| `info/VoicedPartCard.jsx` | One part a seiyuu voiced, on the person page - see [Cards](#cards) |
| `info/CastingCard.jsx` | One appearance, on the character and identity pages - see [Cards](#cards) |
| `info/IdentityCard.jsx` | One identity as a linked card - see [Cards](#cards) |

## CastEditor

The cast of an anime, anime movie, manga, book, h-comic, hentai or game, on
both the Add and the Modify tab. The parent owns `value` and gets every change
through `onChange`, as with `BookUnitsEditor`.

**Nothing in the cast is created before the save.** The editor only reads: to
search characters, identities and seiyuu, to import a cast and to sync from an
original. A character, identity or seiyuu that does not exist yet is marked on
its row and shows a **new** chip ("Created when the media entry is saved").

- The save carries the marks (`lib/castSave.js`) and first asks how to create
  the new characters (`hooks/useCastCreate.jsx`, `CastCreateModal`;
  [New characters in the cast](../admin-pages/add-saving.md)).
- New identities and seiyuu are created without asking.
- Cancel, or a refused save, creates nothing.

### Rows

One row per casting, on two lines: character (or identity), role and photo;
then seiyuu, credited name and remark. Rows show in the order given. Modify
hands over a loaded cast in the detail page's order (`orderLoadedCast`), and
nothing re-sorts while editing.

There are two kinds of row:

- **A main row** is the character as itself: its main identity, `identity_id`
  null. It has no Identity box.
- **An identity row** is the character cast as one of its other identities. It
  holds an `identity_id`, or carries `identity_row`, a form-only marker. It is
  drawn with a **dashed** border, and its drag grip is labelled with the
  identity's name.

**+ Identity** appears on a main row once it has a character. It inserts an
identity row directly after, with the same character and role and nothing
else, because photo, credited name, remark and voices are the identity's own.

An identity row's character is fixed ("identity of <character>"); to cast
someone else, remove the row. A row with no identity yet shows "Pick or create
an identity". **It blocks the save**: Add and Modify check
`castIdentityProblem` first and show a warning toast, because once saved it
would be a second main row of its character.

### Cells

- **Character** (main rows only) - a combobox over `GET /api/character/?name=`.
  Each match shows the entries it already appears in. "Create new character
  named X" is always offered, however many match (`pinned`), and is never
  find-or-create: reusing a match silently would fuse two unrelated casts.
  Picking it leaves `character_id` null and sets `new_character`, the typed
  name as `name_cn` with `display_name_field: "cn"`, plus `gender: "女"` on
  h-comic and hentai (`NEW_CAST_CHARACTER_GENDER`), and a `key` the
  character's identity rows share.
- **Identity** (identity rows only) - lists only that character's identities
  (`GET /api/character-identity/?character_id=`).
  - "Create new identity named X" marks the row's `new_identity`, the typed
    name as `name_cn` with `display_name_field: "cn"`.
  - `Create identity named "<character>" (same as character)` is offered, typed
    text or not, while the character has no identity of its own display name.
    It marks `{same_as_character: true}`; the save copies the character's four
    names and `display_name_field`, never its gender. Typed text equal to the
    character's name gets this choice, not the typed create.
  - Text typed and never picked is settled on leaving the box: an exact match
    (ignoring case) among that character's identities is taken, anything else
    is cleared, so the box never shows a name the row does not hold.
- **Seiyuu** - a list of voice lines, each a seiyuu combobox, a "Voice remark"
  (such as `child` or `ep 13-`) and a remove button, with **+ Another seiyuu**
  below.
  - Not drawn on manga, book and h-comic (`SEIYUU_MEDIA_TYPES` is anime,
    anime-movie, hentai and game), mirroring `ck_casting_voice_scope`, so the
    UI cannot offer what the database will reject.
  - Offers `GET /api/person/?role=seiyuu&scope=` best-rated first, then most
    castings (`byRatingThenAppearances`, `lib/peopleOrder.js`), with the typed
    text's exact, then prefix, then contains matches on top. So the ten shown
    are the best matches, not the first ten of the alphabet.
  - Text typed and never picked is matched on leaving the box against the
    loaded list by display name, ignoring case. Otherwise it marks the voice's
    `new_person` (`{name}`), which the save finds by MAL id, then by name, or
    creates.
  - A row with no voices shows one blank line, which adds nothing to the row
    until it is typed into.
- **Role** - optional, over `CHARACTER_ROLES` (Main, Core, Important
  Supporting, Supporting, Other). A select below `lg`, `QuickPicks` chips from
  `lg` up; clicking the pressed chip clears it. It is the casting's role; the
  save fills the character's own from it when that is blank.
- **Photo** - a `compact` `ImagePicker` with no owner. The picked key rides in
  the row's `photo_file` with the save, its focal point beside it in
  `photo_focus`. Empty means the row falls back to its identity's or the
  character's photo, which the picker shows dimmed from the read-only
  `fallback_photo_file` / `fallback_photo_focus` and never sends. A row moved
  to another character or identity drops that fallback until it is saved or
  synced.
- **Credited name** - what this entry calls the character ("Name in this
  entry").
- **Remark**, and a drag grip (`DragHandle`) writing `position`, which is the
  billing order.

### Toolbar

The toolbar sits above the rows, so it stays in reach however long the cast
grows. A second **+ Add cast member** sits under the last row. A new row goes
at the end, is scrolled into view and takes focus.

Like everything else here, the imports and the syncs change the form only:
nothing is saved until the form is. A status line says what came in and what
was skipped, or shows the server's `detail` on a refusal.

**Import cast from…** (given `franchiseId`) offers the other entries of the
franchise that have a cast (`GET /api/casting/sources`; Modify leaves out its
own entry through `entryId`). Choosing one appends that cast after the rows
already there. Every field is copied, `identity_id`, voices, photo, credited
name and remark included, but not the casting id. Voices are dropped on a type
nobody voices. A row is skipped when this cast already has the same
`(character, identity)`, so the same character under another identity is
imported.

**Import from MAL** and **Import main cast from MAL** (given `malLink`) post to
`/api/casting/mal`, the second asking only for the characters MAL calls Main.
How characters and seiyuu are matched is in
[MAL: a cast import](../../systems/credits-and-tags/mal-import.md).

- The rows are appended, skipping a character already in the cast.
- Those the database lacks come back marked new: a `new_character` with MAL's
  names, id and portrait, keyed `mal:<id>`, and a voice's `new_person`.
- The status line also says how many new characters and seiyuu "will be
  created when the media entry is saved", and any warnings.
- Both buttons are disabled while a request runs ("Importing from MAL…").

**Sync from original** (on each row that has a character, and on an identity
row its identity too) and **Sync all from original** (every such row) ask
`POST /api/casting/originals` in one request. What an original is, and what it
gives, is in
[A cast row and its original](../../systems/credits-and-tags/characters.md#a-cast-row-and-its-original).

- The original's role and voices replace the row's, each only when the original
  has one (a non-blank role, a non-empty voice list), and voices only on a
  voiced type.
- The remark is never touched, because it travels only from cast row to
  character; nor is the credited name, which belongs to this entry alone.
- The row's own photo is always cleared, so it falls back to the original's.
- `entry_id` is null on Add. On Modify it keeps the entry's own rows from
  voting for the seiyuu.
- A row whose character or identity changed while the request was out is left
  alone.

## lib/castSave.js

- `castSavePayload(cast)` - the one cast payload Add and Modify share. Rows
  naming no character, saved or new, are dropped. Each row carries
  `character_id` or `new_character`, `identity_id` or `new_identity`, only the
  voices naming a person or a `new_person`, and the casting fields. "No role"
  and a blank credited name or voice remark go as `null`; the credited name is
  trimmed. Form-only and read-only keys (`identity_name`, `identity_row`,
  `display_photo_*`, `fallback_photo_*`) are dropped.
- `newCastCharacters(cast)` - the distinct new characters, in cast order, by
  `key`: `{key, newCharacter, remark, rows}`, the remark being the first row's.
- `quickCreateCharacter(...)` - the new character as its row holds it, the cast
  row's remark carried over when it has none.
- `withNewCharacters(cast, characters, answers)` - the cast with each new
  character replaced by its answer in every row sharing its key.

## lib/castOrder.js

- `sortCast(cast)` - `CHARACTER_ROLES` order (`castRoleRank`; no role last),
  then `position`.
- `orderLoadedCast(cast)` - sorted the same way and renumbered, so `position`
  is the order shown. Modify applies it on load and again after a save, never
  while editing.
- `isIdentityRow(row)` - the row has an `identity_id` or carries
  `identity_row`.
- `castIdentityProblem(cast)` - the message when a row with a character is an
  identity row with no identity, else null.

## CastSection

The read-only **Cast** slip every AniManga detail page draws (Anime,
AnimeMovie, Manga, Book, HComic and Hentai) from the `useCasting` rows. It
draws nothing for an empty cast. Rows sort by `sortCast`.

**A row** shows:

- a thumbnail, the resolved `display_photo_file` / `display_photo_focus`, and a
  role chip;
- the character's name as a link. An identity row has a dashed frame on the
  thumbnail and a dashed **Identity** chip, its headline is the identity's name
  linking to the identity's page, and "identity of <character>" links to the
  character's;
- a credited name, when the casting has one, as the linked name, with the
  identity's (else the character's) own name in small faint text beneath;
- "voiced by" and every seiyuu as a link, separated by "·", each with its voice
  remark in brackets;
- the casting's `remark` on a line of its own.

Every name is a link when `useEntityHref` gives a path and plain text when it
does not, as for a viewer without `view.character` (characters and identities)
or `view.person` (seiyuu).

**How much is shown.** Collapsed, every Main character. **Show core cast
(+N)** widens to Main and Core, and **Show main cast only** narrows back.
**Show full cast (N)** opens a dialog (`FullCastModal`) listing every row; it
closes on Escape, Close or a press that starts on the backdrop. With no Main
character the collapsed view starts at Core; a cast with neither is shown
whole, with no tier controls.

**Identity rows** of a character that also has a main row in the cast are
**hidden by default**. **Show identities (N)** / **Hide identities** toggles
them, one state shared by the slip and the dialog, not persisted. An identity
row whose character has no main row is always shown and not counted in N. The
tiers and their counts are worked out over the rows the toggle leaves visible.

## Cards

- **`VoicedPartCard`** (the person page's seiyuu groups) leads with the part;
  the entry follows.
  - The picture is the server-resolved `display_photo_file` (casting, else
    identity, else character) and links to the part's page. An identity's has a
    dashed frame and a dashed **Identity** chip beside the role chip.
  - The name is worded as `CastSection`'s rows are: the credited name first,
    the own name beneath, "identity of <character>" on an identity, the voice
    remark in brackets. The casting's own `casting_remark` follows, clamped to
    two lines.
  - The foot is the entry: a small cover, title and year, linking to it.
  - Keyed by `casting_id`, since one entry can hold several parts.
- **`CastingCard`** (the character and identity pages) shows one appearance:
  cover and title linking to the entry; "as <identity>", or "as <credited
  name>" followed by "· <identity>" when it also names one; the casting's
  `remark` clamped to two lines; the year or "Undated"; and every seiyuu as a
  link with its remark in brackets. `hideIdentity` drops the identity for the
  identity page, where every row is that identity; a credited name still shows.
- **`IdentityCard`** shows an identity's photo, display name, every other
  non-empty name and `display_gender`, linking to
  `/identity/<public_id>/<slug>` (plain markup with no `public_id`). `to`
  overrides the link and `label` puts a small caption above the name. The
  identity page uses it for the character too (`label="Character"`) and for the
  character's other identities (`label="Identity"`).
