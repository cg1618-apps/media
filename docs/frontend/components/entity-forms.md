# Entity components: forms

Last verified: 2026-12-16

What the Add, Modify and Delete pages use for people, companies, characters and
tags. All in `src/components/forms` unless the path says otherwise.

## Pickers and tabs

| Component | What it is |
|---|---|
| `PersonSubTabBar` | The eight person types - see [PersonSubTabBar](#personsubtabbar) |
| `SubTabBar` | The underlined tab strip that splits an admin entity list by type. `PersonSubTabBar` renders through it, and the character Modify / Delete pickers pass it `characterRoleTabs(CHARACTER_ROLES)`. It filters what is listed, never the editor |
| `ScopeChips` | The media-type chip row over the person, studio, publisher and character pickers on Modify and Delete - see [ScopeChips](#scopechips) |
| `RecordMerge` | The Delete page's **Merge Into Another …** - see [RecordMerge](#recordmerge) |
| `OptionSubTabBar` | The Options, Tags and Common Options sub-tabs of the System Option tab (`OPTION_SUB_TABS`) |
| `OptionCategorySelect` | The Tier 2 category dropdown on Add, Modify and Delete. A closed `<select>`, so Add cannot coin a category by typing one. Its groups come from `groupTier2Categories` (`lib/optionsPageGroups.js`), the arrangement `/options` reads; a list yielding one section renders flat |
| `FranchiseRibbon` | The Modify editor's "Other entries in this franchise" ribbon: the `entries` sharing `franchiseId`, minus `excludeId`, grouped by series and sorted by display name, each a chip that calls `onOpen`. Nothing without a franchise or siblings. `Modify.jsx` picks the entries, franchise and badge per type |

### PersonSubTabBar

`PERSON_SUB_TABS` is shared by the admin Modify / Delete pages and by the
`/library/person` type filter, so one vocabulary drives all three. The Club tab
carries `gatedType: "h-comic"` and is drawn only for a session that can see the
type.

- It filters a list, so the Add page has no bar. It never scopes the editor,
  because a person is one row that may hold several types.
- `withAll` puts `ALL_PEOPLE_TAB` first. The admin pages pass it, so a person
  holding no type is reachable. It is not in `PERSON_SUB_TABS`, so the library
  filter and the form never see it.
- `personTypeLabel(key)` (`PERSON_TYPE_LABELS_ZH`) is the one place the Chinese
  names live: 導演 director, 製片 producer, 作曲 composer, 作家 author, 畫家
  illustrator, 聲優 seiyuu. Club and Cosplayer have none and read their `label`.
  The person library reads them; the admin sub-tabs keep the English `label`.

### ScopeChips

OR match: none ticked means any scope, and fewer than two choices draws nothing.
What a record's scopes are lives in `lib/entityScopes.js`: a person's (role,
scope) rows, a publisher's stored `scopes`, a studio's or character's credited
`media_types`. The choices are read off the list in `MEDIA_TYPES` order, so a
type the server withheld is never offered.

### RecordMerge

For a media entry, collection, franchise or series; the entity tabs keep their
own merge panels. It draws a picker over `mergeCandidates(type, record, items)`,
the target's `RecordSummaryCard` captioned "Survives", and Confirm Merge, which
names the one-per-record sets the survivor keeps (`onePerRecord(type)`).

- A record is never offered itself, a franchise only franchises of its family
  (`franchiseFamilies`), a series only series of its franchise.
- Confirm posts `resource(type).merge(target)` with the record as `source_id`.
- The page passes its own search box as `renderPicker`.

## Field sets

| Component | What it is |
|---|---|
| `EntityProfileFields` | The profile inputs the entity forms share - see [EntityProfileFields](#entityprofilefields) |
| `CharacterFirstsFields` | A **First Appearances** header and three text inputs (**First Mention**, **First Appearance**, **First Encounter**), each with the `CHARACTER_FIRST_PLACEHOLDER` notation and a hint. Rendered last by both `CharacterFields` and `IdentityFields`, so a character and an identity edit their firsts the same way |
| `PublisherScopePills` | A publisher's media types - see [PublisherScopePills](#publisherscopepills) |
| `WorkImagesEditor` | A person's gallery of works - see [WorkImagesEditor](#workimageseditor) |
| `EntityModifyNotes` | `{ ownerType, ownerId }`: an entity's **Structured Notes** card on its Modify editor, `NotesTemplate` for that owner. Rendered outside the editor's form; nothing without an `ownerId` |
| `GenreLabelFields` | The **Genres & Labels** section of eight media types - see [Tags](#tags) |

### EntityProfileFields

- **`GenderField`** - `QuickPicks` chips for 男 and 女 beside a closed select of
  "—" plus every value, both editing the one value. `kind` picks the
  vocabulary: `"character"` (default) is `GENDERS`, `"person"` is
  `PERSON_GENDERS`. It stores `""` for unset, which the savers send as null. It
  takes the left half of its row, and `beside` fills the right (the character
  form's My Rating).
- **`PhotoFallbackField`** - Modify only, since an unsaved row has no entries.
  "— Auto (latest with cover) —" plus the row's entries from `GET
  /api/{character|person}/{id}/entries`, once each, labelled `name (year)
  [type]`. Its hint follows `ownerType`: a character's chosen entry lends its
  casting photo before its cover, a person's only its cover. It writes
  `photo_fallback_entry_id`, which the Modify tab's `PUT` carries.
- **`ContentRatingField`** - the person, studio and publisher forms' **Content
  rating** select over `CONTENT_RATINGS`, never blank (an unset form reads as
  normal). Every Add and Modify save sends its `content_rating`.

The viewer's own rating is not here: it is `MyRatingFields`.

### PublisherScopePills

One row of media-type pills (Anime, Anime Movie, Manga, Book, Comic, Game) on
the Publisher Add and Modify tabs, writing the `scopes` list the POST/PUT body
carries. It is `PersonRoleMatrix`'s shape with no role axis, since a publisher
holds exactly one role.

- Clicking a held pill removes it. This is the only path that *narrows* a
  publisher, since credit writes and `POST /api/publisher` are additive.
- The list is rebuilt in the component's own order, so the value posted does not
  depend on click order.
- It mirrors `legal_scopes("publisher")` in `app/utils/credit_roles.py`: a
  seventh media type added there must be added here.

### WorkImagesEditor

In `PersonFields`, on Modify only (it needs a saved person) and only while the
form's roles hold `author` or `illustrator` (`holdsGalleryRole`,
`lib/workImages.js`). **Every action saves at once**, over
`/api/person/{id}/work-images`:

- **Upload pictures** POSTs every chosen file in one multipart request (field
  `files`) and appends them.
- A caption PATCHes on blur when it changed.
- The **Content rating** select (Normal / Borderline (15+) / Unrestricted
  (18+), Normal for a picture carrying none) PATCHes as soon as it changes. The
  server then withholds the picture from a viewer whose mode is narrower.
- A drag, or ArrowUp / ArrowDown on a grip, PUTs the whole `attachment_ids`
  order. It shows at once and is put back if it fails.
- The × DELETEs the picture.

A refusal, such as the 422 for a role ticked but not yet saved, shows the
server's `detail` under the list.

## Auto-fill and external search

### EntryAutofillSearch

The "Auto-fill from existing entry" box at the top of every media Add tab. It
filters `items` in the browser on the names `names(item)` returns: up to ten
hits, each with its title, badge and franchise. The picked entry goes to
`onPick`, and the box clears itself.

Which fields a pick copies is the caller's (`buildAutofillPatch`), and the copy
is fill-only: it never overwrites or clears a field the form already holds
(`fillOnlyAutofillPatch`). `loading` disables the box while the tab's list is
still arriving.

### ExternalSearchBox

The Add tab's external search, over MAL, TMDB, Open Library, Comic Vine or IGDB,
which all answer the same `ExternalSearchResult` rows. `searchUrl(q, limit)` is
an `api/endpoints.js` builder, `source` names the source in the placeholder, the
aria label and the notes, and `hint` puts a line under the box. Which tab uses
which source is in [Autofill and external search](../admin-pages/add-autofill.md).

- It searches as you type, from two characters on; a stale answer is dropped.
- **`submitOnEnter`** searches only on Enter, for Comic Vine's 200-an-hour
  budget. Until then the list holds one `Search <source> for "<text>"` row to
  tap, for a phone ([Dropdown lists](config-and-filters.md#dropdown-lists)).
- Enter never submits the surrounding form, nor does a phone keyboard's
  unreadable Enter.
- A failed search shows the server's `detail` (a 502) or a generic line for a
  network failure, never "No matches".
- Rows show the cover or a placeholder block, title, `title_alt`, year and
  `detail`.

**What a pick writes is the caller's**, built in `lib/externalPick.js`:

| Helper | What it does |
|---|---|
| `makeExternalPick` | Writes the id, the link and a name, each only where the form holds none. On a form linked to a different record of that source (`pickConflict`) it writes nothing and toasts "Already linked to <source> <held> - clear it first to link another." |
| `makeTmdbPick` | Resolves a TMDB ref to the IMDb id before writing. `idField: null` writes the link alone, for the person tab's IMDb box |
| `makeMalPick` | Then fills a MAL record's prefill into the fields still blank or at their starting value. Fetches nothing on a form linked to a different MAL record |
| `makeIgdbPick` | Game and h-game: then fills the CN and JP names IGDB holds, each only where blank, dropping an answer that arrives after another pick |

## Tags

`GenreLabelFields` is the **Genres & Labels** section of the types in
`GENRE_LABEL_TYPES`, on both tabs: one `MultiSelect` per field in
`GENRE_LABEL_FIELDS`, each offering its category's values scoped to `mediaType`
or to no type. It draws the `TagReplace` pickers below the three and a
`TagCompare` under each. Game draws its own Genre, Theme and Label, and the
gated types their own genres, so none of them uses it.

**`TagReplace`** is the two pickers beside a form's classification tags, drawn
from one prop, `tags`, the form's `useTagSources`. `GenreLabelFields`, game
(Genre and Label), h-game (Genre and the three H genres), h-comic and hentai
(the three H genres) draw it, the last three with `what="genres"`, since they
carry no label.

- Both pickers offer the same media entries, each with its tag count. When the
  form has a series they split into **This series** and **Rest of the
  franchise**; without one the list is flat.
- **Replace genres & labels from…** *replaces* every one of the fields with that
  media entry's value: a field the source has empty is cleared, not kept. A
  status line reads "Replaced genres & labels with <media entry>'s. Save to keep
  them." Nothing is saved until the form is.
- **Compare with…** sets the comparison `TagCompare` draws; its blank option
  clears it.
- Nothing is drawn when there is no franchise or no media entry to offer.

**`TagCompare`** (`{ tags, field, value }`) sets the compared media entry against
the form's current, unsaved value of one field, as read-only chips in up to
three runs: **Shared** (ink), **Only here** (muted) and **Only there** (muted). A
run with no tag is left out. Tags are compared as written, after trimming.

**`hooks/useTagSources.js`** is what both read: `useTagSources({ mediaType,
franchiseId, seriesId, entryId, fields, what, onChange })`.

- It reads `GET /api/<type>/?franchise_id=`, through the viewer's visibility, and
  offers the media entries of that one type, other than `entryId`, carrying at
  least one of `fields`. Tags are scoped per media type, so no other type's are
  offered.
- The list is read again when `entryId` changes (Modify switching media entry in
  place keeps the form mounted) and when either picker is focused. A replace or a
  comparison first reads the picked media entry itself, falling back to the
  listed copy. So neither ever uses tags from before the source's last save.
- The comparison is dropped when the media type, franchise, series or `entryId`
  changes, or when the compared media entry leaves the offered list.
- It also exports `splitTags(value)`: a comma string or an array as its trimmed,
  non-blank tags.

## Hooks

| Hook | What it is |
|---|---|
| `hooks/useCasting.js` | The query over `GET /api/casting/{media_type}/{entry_id}`, read by Modify, by the AniManga detail pages' Cast section and by the h-comic page, which also hands the cast's names to the Highlights `names` inputs. A cast is saved inside its media entry's Add or Modify request (`castSavePayload`), not by a request of its own |
| `hooks/useCastCreate.jsx` | `confirmNewCast(cast)`: answers the cast unchanged, without asking, when it holds no new character. Otherwise it shows `CastCreateModal` and answers the cast with every new character replaced by its answer, or `null` on Cancel. Add and Modify call it once per save, after their checks |
| `hooks/useCreditSort.js` | The credit lists' one sort and direction, with `options` (`creditSortOptions(ownData)`) and `sorted(entries, mediaType)` |
