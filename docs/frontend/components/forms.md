# Components: forms

Last verified: 2026-12-16

`src/components/forms`. The forms for people, companies, characters and tags
are in [Entity components: forms](entity-forms.md), the cast editor in
[cast](cast.md), and `SuggestList`, the one panel under every type-or-choose
input, in [Dropdown lists](config-and-filters.md#dropdown-lists).

## Which input to use

| Component | Use it for |
|---|---|
| `FormField` | `Field` (label, input, hint), the input classes and `SectionHeader` - see [Fields and marks](#fields-and-marks) |
| `ComboBox` | Picking one existing record, by id - see [ComboBox](#combobox) |
| `MultiSelect` | A tags field: several values, or one with `max={1}` - see [MultiSelect](#multiselect) |
| `SuggestInput` | Free text with suggestions - see [SuggestInput](#suggestinput) |
| `QuickPicks` | One value as chips: a click picks, a click on the pressed chip clears to `""`, and a value the options do not hold presses nothing. Used for the 男 / 女 chips beside Gender, a character's Role, a cast row's role from `lg` up, and the 待補充 note's common notes |
| `ChoiceChips` | Several values of a fixed vocabulary as chips, for the h-game form's six lists. The value is a list or `null`: two state chips, None and Unknown, set `[]` and `null` outright, so "none of these" and "not recorded" stay two answers. The list is rebuilt in vocabulary order on every toggle |
| `ReleaseDateInput` | A release date, which may stop at the year or the month |
| `ImagePicker`, `FocusPicker` | Any image field: none is typed by hand anywhere - see [ImagePicker](#imagepicker) |
| `ScopePicker`, `OptionSubTabBar`, `OptionCategorySelect` | The System Option tabs' scope picker, sub-tabs and category select |

### ComboBox

`onSelect(id, label)`. `disabled` makes the input inert and opens no list;
`ariaLabel` and `clearLabel` (default "Clear") name the input and its clear
button(s).

- Ten results at most, in the order `items` came in.
- `rankMatches` (off by default) puts exact matches first, then prefix, then
  contains, keeping that order inside each tier.
- An item marked `pinned` is an action rather than a match, such as the cast
  editor's "Create new character named X". It is filtered like the rest but
  always shown, after the matches, and not counted in the ten.

### MultiSelect

- **Two caps that read alike**: `limit` is how many options the dropdown
  *shows* (`null` for all), `max` is how many values can be *selected*, a pick
  past it replacing the oldest. A single-value tag field such as
  `exclusive_source` passes `limit={null} max={1}`.
- `idleOptions` is what an empty box offers, `options` by default. A studio
  field passes `getIdleSourceValues`, the studios of the form's own media type.
- Typed text always searches every option, ranked exact, prefix, contains, so a
  most-used-first list stays most-used first inside each tier.
- Text no option equals goes in as a custom value, on Enter or from the `Add
  "<text>"` row the list ends with, the tap target on a phone. Leaving the
  field drops the typed text rather than adding it, so a stray tap away mints
  no vocabulary value.

### SuggestInput

A free-text input over a list of strings. It is what replaces a `<datalist>`,
and the app has none.

- It opens on focus, narrows as you type (the option already typed left out),
  and keeps whatever is typed.
- ArrowUp / ArrowDown highlight, and Enter or a press picks. Enter with nothing
  highlighted keeps the typed text. The first Escape closes the list and the
  next reaches the caller's `onKeyDown`.

### Fields and marks

- `SectionHeader` carries its title as `data-form-section`, so a test can read
  a form's section order.
- A `Field` given `markKey` draws the field's Does not exist button beside its
  label and, while marked, the greyed mark in place of its input and hint (see
  `CompletenessContext` in [Contexts](data-layer.md#contexts)).
- `FieldMark` holds `MarkButton`, `MarkedValue` and `MarkableBlock`, the mark
  for a block that is not one `Field`: Cast, Units.
- `CompletenessTier` is Modify's tier on Save.

## Shared form sections

| Component | What it draws |
|---|---|
| `FormMarksSection` | The card at the top of Add and Modify holding `EntryFlags`, the 待補充 control and `ContentLabelPicker`, each passed as a child by the page. Draws nothing when given no child |
| `EntryFlags` | The type's flag checkboxes (`config/entryFlags.js`), each with one label that is also its accessible name; nothing for a type without flags |
| `ContentLabelPicker` | An entry's or a group's content labels - see [below](#contentlabelpicker) |
| `FamilyLineageFields` | The franchise and series row every media entry form opens with - see [below](#familylineagefields) |
| `EntryNameFields` | The name inputs of every entry form and of the collection, franchise and series forms: CN \| EN, Romaji \| JP (or KR), Alt full width, whatever order `names` lists them in. A lone name keeps the left half, and none is marked required. `shows(key)` narrows the list at render time; h-comic passes its region's `showsField` |
| `EntityNameFields` | The four name inputs of every entity form, named "Name (<label>)": Chinese \| English, then Japanese \| Alternative. The layout is fixed, so `fields` (`STUDIO_NAME_FIELDS`) keeps the en, cn, jp, alt display-name fallback order |
| `MalAnilistScores` | The **Scores** section, header included, of anime, anime movie, manga and book: MAL Rating \| MAL Rank (text), then AniList Rating \| AniList Rank \| AniList Popularity Rank |
| `CoverFields` | The **Cover** section, header included, that closes every entry form. Without an `ownerId` a picked image is kept as `pending_image_id`, which Add's one request carries as `cover_image_id` (or `image_id` for a studio, publisher, person or character), for the server to attach in the save's commit |
| `MyRatingFields` | The viewer's own **My Rating** on the Add and Modify group and entity tabs, plus **Expectation** for a tier (under its `EXPECTATION_FIELD`). Nothing without `self.list`. It only edits the form: the record's save carries the changed values under `rating` (`ratingSaveExtra`). The Identity tabs alone send them to `/api/me/ratings` after the identity's save (`useFormRatingSaver`) |
| `DefaultValueControl` | One field's editor on `/defaults`. For the repeaters (`sources` everywhere, `copies` on game) it draws `SourcesEditor` and `GameCopiesEditor` themselves, so default rows are built in the UI that will show them on Add |
| `QuoteForm`, `QuoteEntryPicker`, `MemeForm`, `MemeOwnerPicker` | The quote and meme forms and their owner pickers |

### ContentLabelPicker

One control for Add and Modify, so the two pages cannot drift. It takes
`owner={{kind, mediaType?, id}}` (`kind` is `entry`, `collection`, `franchise`
or `series`), or on Add, where nothing has an id yet, `ownerType` (the tab).

- `required` draws a gated type's required label checked and locked.
- `entryLabelKeys(mediaType, keys)` and `groupLabelKeys(kind, keys,
  franchiseType)` give the `content_labels` a save carries, with the required
  label added back. For a collection or series `groupLabelKeys` adds only
  `nsfw`, since no group but a franchise has a required label.
- `onLoaded` reports the set as loaded, before any edit. Modify's Save uses
  `labelsAdded(loaded, chosen)` to confirm an added label, and
  `entryHiddenFromSession(type, id)` to report one that hid the entry
  ([/modify](../admin-pages/modify.md#modify-modifyjsx)).
- `GROUP_SCOPE_NOTES` holds each group tier's footnote (an entry's picker draws
  none), `GROUP_HIDES` the wording of Modify's confirm, and `LABELLABLE_TABS`
  is the one list of tabs that carry labels.

### FamilyLineageFields

Wrapped by each type's `<Type>LineageFields`. Which franchises it offers is
given one of two ways; with neither, every franchise is offered:

- **`family`**, for the gated types: only the franchises of one family
  (`inFranchiseFamily`). All three use the restricted family, so an h-comic and
  its hentai adaptation can share a franchise, and one doujin franchise can
  hold all three types.
- **`accepts(franchise_type)`**, a predicate over the comma-joined type (null
  when untyped). A mainstream type accepts its own franchise type or an untyped
  one: anime `Anime`, anime movie `Anime Movie`, book `Book`, `Anime` or
  `Manga`.

Series is drawn only when `seriesItems` is given, so anime movie has none. The
items come from `seriesPickerItems`, which carries each series' parent as
`franchiseId`. The picker offers:

- the picked franchise's series;
- none while a new franchise is typed;
- with the franchise blank, the series under a franchise it offers. Picking one
  fills the franchise with its parent.

The franchise and series already chosen stay offered whatever the rule, so
Modify still names them. Retyping the franchise drops the series.

## Repeaters

The parent owns the array: every add, remove, edit and reorder goes out through
`onChange`, and the array handed in is never mutated.

### SourcesEditor

The one editor of every Add and Modify tab's `sources` field.

- **Access rows** for the `main`, `other` and `restricted` platform pickers.
  `showAccess={false}` drops the group, which is how a game gets a Sources card
  with references only.
- **Reference rows** (always the `main` bucket) for the Reference Source
  dropdown. It never takes a `usage` filter, since `usage` is Platform-only.
- **Guide rows**, on a game or an h-game: **Guides and Notes** (`other`) and
  **Restricted Guides and Notes** (`restricted`), kept apart from the Other and
  Restricted Sources lists. Each row is a free-text name, suggesting the `Guide
  Source` values, and an optional link.
- **Restricted names**: `restrictedSources` (`{ prefill, suggestions }`) offers
  its `suggestions` on the restricted rows, and a **Prefill suggested** button
  adds the missing `prefill` names, without restricting what may be typed. It is
  looked up from `mediaType` and the picked prefill
  (`RestrictedPrefillContext`, `lib/restrictedSources.js`) unless passed;
  h-comic passes it, for its region.
- `showRestricted={false}` drops the restricted group and the restricted
  guides. `/defaults` does so, since it picks those names separately with
  `RestrictedPrefillEditor`, exported from the same file.

### BookUnitsEditor

The `book_unit` rows the book tabs send as `units`. A row's first line is kind,
key, CN and EN name and an arc's chapter count; its second, the JP and TW
release dates and the cover.

- Kind choices come from `kindsForType(book.type)` (`lib/bookUnits.js`), and
  each row previews its `unitDisplayKey` before the save.
- A new row's key is prefilled as its kind's next key, counted within that
  kind: "Vol 1", "Arc 3" (`nextUnitKey`). A key still in that shape follows the
  row when its kind changes ("Vol 1" becomes "Story 1"); a typed key never does.
- Dates are free text, marked `aria-invalid` when not `YYYY` / `YYYY-MM` /
  `YYYY-MM-DD`.
- The cover attaches through the image library at once (`ownerType="book-unit"`),
  so a row not saved yet shows "Cover after saving" instead. `bookUnitPayload`
  never sends it, because the library writes it.
- `bookFieldsPayload` keeps a row that holds nothing but a date.
- No rating or remark: those are each reader's own, set on the detail page.

### GameCopiesEditor

The `game_copy` rows a game's or an h-game's Add and Modify tab sends as
`copies`, and the Copies section's `MyCopiesEditor` sends to `/api/me/copies`.
`position` is renumbered 1..n on every change.

## ImagePicker

An inline "upload or choose from the library" control, used by every entry tab,
the person, character, publisher and studio forms, `QuoteForm` and `MemeForm`,
and, compact and without an owner, each `CastEditor` row.

**Upload and attach are two calls in sequence**, since an image can exist in the
library with no owner. Without an `ownerId` (a quote or meme not saved yet) the
attach is skipped silently: the upload succeeds and hands back a storage key for
the form to save. With one, an attach failure (an unsupported owner type, or
the content-label 404) is shown.

**Choose from library** opens a modal with two tabs:

- **Library** lists `image` rows, opened on Unused, newest first, 60 per page,
  with chips for Unused and Not on this machine, a Used on select and a
  filename search.
- **From an entry** searches entries by title (two characters minimum) and
  shows only those with a stored cover. Picking one copies that cover into the
  library (`POST /api/images/from-entry`) and goes on exactly as a library pick
  does, for every owner type. A failed copy is shown in the modal and changes
  nothing.

The copy is the owner's own library image: replacing, removing or deleting the
source entry's cover never touches it. It is served from `/static/library/`
like every upload, with no content-label gate, so a cover copied from a
labelled entry is shown wherever its new owner is
([the decision](../../notes/decisions/2026-11-20-entry-covers-are-copied-into-the-library.md)).

**Remove** has the same split. With an `ownerId` it clears the owner's image on
the server at once (`DELETE /api/images/owners/{type}/{id}/{role}`: attachment,
mirror column and the file downloaded for the owner) and then empties the form,
so the next Replace downloads a fresh cover. Without one it only empties the
form. A downloaded cover's URL belongs to the owner, not the picture, and the
browser holds it for a day, so the picker refetches and versions its preview
when a removed cover is replaced.

**Focus.** Given `onFocusChange` and the current `focus`, it offers **Adjust
position & zoom** while it holds an image, which opens `FocusPicker`. Every way
of changing the picture calls `onFocusChange(null)`, because a focus belongs to
the picture it was set on; a form that kept the old value would stamp it onto
the new picture on save. `QuoteForm` and `MemeForm` pass none, because those
images are drawn uncropped.

**Compact.** `compact` draws the same actions on one line, a thumbnail and icon
buttons with the same accessible names, for a picker among other cells. Given
`fallback` (`{file, focus}`) and no `value`, it draws that picture at half
opacity, alt "Fallback image", with no Remove: what the record falls back to,
shown and never passed to `onChange`.

### FocusPicker

The modal behind Adjust position & zoom: the whole image with a marker on the
focal point, and live previews in a 2:3 card and a square, drawn through
`focusStyle` as every page will.

- A click or a drag moves the marker; the arrow keys nudge it by 1%, 10% with
  Shift.
- The **Zoom** slider runs 1 to 4 in steps of 0.05, **Zoom out** / **Zoom in**
  in steps of 0.25. **Fit whole image** is the step below zoom 1: Zoom out at 1
  fits, and Zoom in or the slider leaves fit at zoom 1.
- **Reset to centre** resets point, zoom and fit. **Done** hands back the stored
  string, null for the centre at zoom 1. **Cancel**, Escape or the backdrop
  cancels.
