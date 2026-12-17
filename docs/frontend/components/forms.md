# Components: forms

Last verified: 2026-12-16

- **`components/forms`** — `FormField` (`Field`, the input classes, and
  `SectionHeader`, which carries its title as `data-form-section` so a test
  can read a form's section order; a `Field` given `markKey` draws the
  field's Does not exist button beside its label and, while marked, the
  greyed mark in place of its input and hint - see `CompletenessContext`),
  `FieldMark` (`MarkButton`, `MarkedValue` and `MarkableBlock`, the mark for
  a block that is not one `Field`: Cast, Units), `CompletenessTier` (Modify's
  tier on Save), `ComboBox` (`onSelect(id, label)`;
  `disabled` makes the input inert and opens no list, `ariaLabel` names the input and `clearLabel` (default "Clear") names the clear button(s); `rankMatches` orders what the typed text matches exact, then prefix, then
  contains, each tier in the order `items` came in — off by default, where
  matches keep the order of `items`; ten results at most, not counting an
  item marked `pinned` — an action rather than a match, such as the cast
  editor's "Create new character named X" — which is filtered like the rest
  but always shown, after the matches),
  `MultiSelect` (two caps that read alike: `limit` is how many options the
  dropdown *shows* — `null` for all — and `max` is how many values can be
  *selected*, a pick past it replacing the oldest; single-value tag fields
  such as `exclusive_source` pass `limit={null} max={1}`; `idleOptions` is
  what an empty box offers, `options` by default — a studio field passes
  `getIdleSourceValues`, the studios of the form's own media type — while
  typed text always searches every option, ranked through `lib/suggest.js`'s
  `rankByMatch`: exact, then prefix, then contains, each tier in the order
  `options` came in, so a most-used-first list stays most-used first inside
  each tier. Text no option equals goes in as a custom value - on Enter, or
  from the `Add "<text>"` row the list ends with while such text is typed,
  the tap target on a phone. Leaving the field drops the typed text rather
  than adding it, so a stray tap away mints no vocabulary value),
  `SuggestInput` (a free-text input over a list of strings: opens on focus,
  narrows as you type through `lib/suggest.js` — prefix matches first, then
  contains, the option already typed left out — and keeps whatever is typed;
  ArrowUp/ArrowDown highlight, Enter or a press picks, Enter with nothing
  highlighted keeps the typed text, the first Escape closes the list and the
  next reaches the caller's `onKeyDown`; it is what replaces a `<datalist>`,
  and the app has none), `SuggestList` (see "Dropdown lists" below),
  `ReleaseDateInput`, `ScopePicker`, `OptionSubTabBar`,
  `OptionCategorySelect`,
  `MyRatingFields` (`kind` = the owner type; the viewer's own **My Rating**
  on the Add and Modify group and entity tabs, plus **Expectation** for a
  tier, held under its `EXPECTATION_FIELD`; renders nothing without
  `self.list`, and only edits the form - the record's own save carries the
  changed values under `rating` (`ratingSaveExtra`, `lib/recordRating.js`);
  the Identity tabs alone send them to `/api/me/ratings` with
  `useFormRatingSaver` after the identity's save),
  `ContentLabelPicker` (one owner-agnostic control for both Add and Modify —
  it takes `owner={{kind, mediaType?, id}}`, `kind` being `entry`,
  `collection`, `franchise` or `series`, or on Add, where nothing has an id
  yet, `ownerType` (the tab), and reads and writes that owner's
  label set through the one URL builder, so the two pages cannot drift;
  `GROUP_SCOPE_NOTES` holds each group tier's footnote - an entry's picker
  passes no `scopeNote` and draws none - and `GROUP_HIDES` the
  wording of Modify's confirm; `LABELLABLE_TABS` exported beside it is the one list of tabs
  that carry labels. Its `required` prop
  draws a gated type's required label checked and locked, and
  `entryLabelKeys(mediaType, keys)` / `groupLabelKeys(kind, keys,
  franchiseType)` - the `content_labels` a save's one request carries - add
  it back to the set; for a collection or series `groupLabelKeys` adds only
  `nsfw`, since no group but a franchise has a required label. `onLoaded` reports the set as loaded, before any
  edit; `labelsAdded(loaded, chosen)` and
  `entryHiddenFromSession(type, id)` are what Modify's Save uses to confirm an
  added label and to report one that hid the entry — see `admin-pages.md`),
  `SourcesEditor` (the one shared editor for every Add
  and Modify tab's `sources` field; produces `access` rows for `main`/`other`/
  `restricted` platform pickers and always-`{kind:"reference", bucket:"main"}`
  rows for the Reference Source dropdown - which never takes a `usage` filter,
  since `usage` is Platform-only; on a game or an h-game two groups of
  `kind:"guide"` rows, **Guides and Notes** (`other`) and **Restricted Guides
  and Notes** (`restricted`) - each row a free-text name, suggesting the
  `Guide Source` common option's values, and an optional link - kept apart from the Other and Restricted Sources
  lists; `showAccess={false}` drops the access group
  outright, which is how a game gets a Sources card with references only;
  `restrictedSources` - `{ prefill, suggestions }`, looked up from
  `mediaType` and the picked prefill (`RestrictedPrefillContext`) in
  `lib/restrictedSources.js` unless passed, which h-comic does for its
  region - offers `suggestions` on the restricted rows through `SuggestInput` and a
  **Prefill suggested** button that adds the missing `prefill` names, without
  restricting what may be typed; `showRestricted={false}` drops the
  restricted group, and the restricted guides with it, which `/defaults` does since it picks those names
  separately. The same file exports `RestrictedPrefillEditor`, one prefill
  pick on `/defaults`: a list of names edited as restricted rows, every
  available name offered),
  `DefaultValueControl` (one field's editor on `/defaults`; for the repeater
  fields — `sources` everywhere, `copies` on game — it renders `SourcesEditor`
  and `GameCopiesEditor` themselves, so the default rows are built in the same
  UI that will show them on the Add form), `BookUnitsEditor` (
  — edits the `book_unit` rows the Add/Modify book tabs send as `units`:
  kind, key, CN/EN name and an arc's chapter count on a row's first line, and
  on its second the unit's JP and TW release dates (free text, marked
  `aria-invalid` when not `YYYY` / `YYYY-MM` / `YYYY-MM-DD`, on every kind)
  and its cover - a `compact` `ImagePicker` with `ownerType="book-unit"` and
  the unit's `system_id`, which attaches through the image library at once,
  so a row not saved yet shows "Cover after saving" instead. A new row's key
  is prefilled as its kind's next key, counted within that kind - "Vol 1",
  "Arc 3" (`nextUnitKey` in `lib/bookUnits.js`) - and a key still in that
  shape follows the row when its kind is changed ("Vol 1" becomes "Story 1");
  a typed key never does. No rating or
  remark, which are each reader's own and set on the detail page;
  `bookUnitPayload` (`lib/payloads.js`) sends a row's own fields only, its
  two dates included and its cover never (the library writes it), and
  `bookFieldsPayload` keeps a row that holds nothing but a date;
  kind choices come from `kindsForType(book.type)` in `lib/bookUnits.js`,
  and previews each row's `unitDisplayKey` placeholder before save. The
  two-stage reading cursor stepper (`arcStep`, same module) lives in the
  tracker components below, not here), `QuoteForm`,
  `QuoteEntryPicker`, `MemeForm`, `MemeOwnerPicker`, `FamilyLineageFields`
  (the franchise | series row every media entry form opens with, wrapped by
  each type's `<Type>LineageFields`. Which franchises it offers is given one
  of two ways: `family`, for the gated types - only the franchises of one
  franchise family, through `inFranchiseFamily`; for all three the
  restricted family, so an h-comic and its hentai adaptation can share a
  franchise and one doujin franchise can hold all three types - or
  `accepts(franchise_type)`, a predicate over the comma-joined franchise type
  (null when untyped): a mainstream type accepts its own franchise type or an
  untyped one - anime `Anime`, anime movie `Anime Movie`, book `Book`,
  `Anime` or `Manga`. With neither, every franchise is offered. Series
  renders only when `seriesItems` is given, so anime movie has none; the
  items come from `seriesPickerItems` (`lib/seriesPickerItems.js`), which
  carries each series' parent as `franchiseId`, and the picker offers the
  picked franchise's series, none while a new franchise is typed, or with
  the franchise blank the series under a franchise it offers - picking one
  of those fills the franchise with its parent. The franchise and series already chosen stay offered whatever
  the rule, so Modify still names them; retyping the franchise drops the
  series),
  `EntityNameFields` (`{ form, update, fields }`: the four name inputs of
  every entity form, each labelled and named "Name (<label>)", as Chinese |
  English then Japanese | Alternative - a fixed layout, so `fields`
  (`STUDIO_NAME_FIELDS`) keeps the en, cn, jp, alt display-name fallback
  order),
  `EntryNameFields` (`{ f, u, prefix, label, names, shows, placeholders }`:
  the name inputs of every entry form and of the collection, franchise and
  series forms (prefix `collection`, `franchise`, `series`), laid out CN | EN, Romaji | JP (or KR),
  Alt full width, whatever order `names` lists them in; a lone name keeps the
  left half, none is marked required, and `shows(key)` narrows the list at
  render time - h-comic passes its region's `showsField`), `MalAnilistScores`
  (`{ f, u }`: the **Scores** section, header included, of anime, anime movie,
  manga and book - MAL rating, MAL rank as text, AniList rating, rank and
  popularity rank, as MAL Rating | MAL Rank, then AniList Rating | AniList
  Rank | AniList Popularity Rank), `EntryFlags` (`{ type, f, u }`: the
  type's flag checkboxes from `config/entryFlags.js`, each with one label
  that is also its accessible name; nothing for a type without flags),
  `FormMarksSection` (the card at the top of Add and Modify holding
  `EntryFlags`, the 待補充 control and `ContentLabelPicker`, each passed as
  a child by the page; draws nothing when given no child), `CoverFields` (`{ f, u, ownerType, ownerId }`: the **Cover**
  section, header included, that closes every entry form; without
  `ownerId` a picked image is kept as `pending_image_id`, which the Add
  page's one request carries as `cover_image_id` - or `image_id` for a
  studio, publisher, person or character - for the server to attach in the
  save's commit), `ChoiceChips` (a
  multi-choice field over a fixed vocabulary as toggle chips, for the h-game
  form's six lists: the value is a list or `null`,
  and two state chips, None and Unknown, set `[]` and `null` outright, so
  "none of these" and "not recorded" stay two answers; the list is rebuilt in
  vocabulary order on every toggle), `QuickPicks` (its single-choice
  sibling, drawn with the same chip classes: one chip per option, the value a
  plain string, a click picks and a click on the pressed chip clears to `""`;
  a value the options do not hold presses nothing. Used for the 男 / 女 chips
  beside the Gender select, a character's own Role, a cast row's role from
  `lg` up, and the 待補充 note's common notes),
  `GameCopiesEditor`
  (the `game_copy` rows a game's or an h-game's Add/Modify tab sends as `copies`, and the
  Copies section's `MyCopiesEditor` sends to `/api/me/copies`; controlled
  exactly like `BookUnitsEditor` — the parent owns the array, every add /
  remove / edit / reorder goes out through `onChange` with `position`
  renumbered 1..n, and the array handed in is never mutated), `ImagePicker`
  (an inline "upload or choose from the library" control: upload
  (`POST /api/images`) and attach (`POST /api/images/{id}/attach`) are two
  separate calls made in sequence, since an image can exist in the library
  with no owner. A brand-new quote or meme has no `ownerId` until first
  saved, so attach is silently skipped in that one case — the upload still
  succeeds and hands back a storage key for the form to persist on save; once
  an `ownerId` exists, an attach failure (an unsupported owner type, or the
  content-label 404) is surfaced rather than swallowed. **Choose from
  library** opens a modal with two tabs. **Library** lists `image` rows
  (opened filtered to Unused, newest first; chips for Unused and Not on this
  machine, a Used on select, a debounced filename search, 60 per page).
  **From an entry** searches entries by title through `useGlobalMediaSearch`
  (`GET /api/search/`, debounced, two characters minimum) and shows only the
  hits with a stored cover, each as its cover thumbnail
  (`thumbUrl(getCoverUrl(...))` in the entry's own focus), title and media
  type. Picking one copies that cover into the library
  (`POST /api/images/from-entry`, `useCopyEntryCover`) and hands the returned
  image row to the same handler as a library pick, so attach, the focus reset
  and an Add form's `pending_image_id` behave exactly as for any library
  image, for every owner type including book units, quotes and memes. A
  failed copy is shown in the modal and changes nothing. The copy is the
  owner's own library image: re-downloading, removing or deleting the source
  entry's cover never touches it, and it is served from `/static/library/`
  like every upload, with no content-label gate, so a cover copied from a
  labelled entry is shown wherever its new owner is (see
  [the decision](../../notes/decisions/2026-11-20-entry-covers-are-copied-into-the-library.md)).
  **Remove** is the
  inverse, with the same split: given an `ownerId` it clears the owner's image
  on the server at once (`DELETE /api/images/owners/{type}/{id}/{role}` —
  attachment, mirror column and the file downloaded for the owner) and only
  then empties the form, so the next Replace downloads a fresh cover; without
  one it only empties the form. A downloaded cover's URL belongs to the owner,
  not the picture, and the browser holds it for a day, so when a removed cover
  is replaced the picker refetches it with `cache: "reload"` and versions its
  preview URL. `compact` draws the same three actions on one line - a
  thumbnail and three icon buttons with the same accessible names - for a
  picker that sits among other cells. Given `onFocusChange` (and the current
  `focus`), it also offers **Adjust position & zoom** while it holds an image - an
  outline button in the full picker, a crosshairs icon button with that
  accessible name in the compact one - which opens `FocusPicker`; and every
  way of changing the picture (upload, choose, remove) calls
  `onFocusChange(null)`, because a focus belongs to the picture it was set on
  and the server resets it on every attach and clear for the same reason - a
  form that kept the old value would stamp it onto the new picture on save.
  The compact thumbnail is cropped, so it applies the focus inside a
  clipping frame; the full
  picker's preview is uncropped. A compact picker given `fallback`
  (`{file, focus}`) and no `value` draws that picture in the thumbnail at
  half opacity, alt "Fallback image", with no Remove - it is what the record
  falls back to, shown and never passed to `onChange`. Used by every entry Add/Modify tab, the
  person, character, publisher and studio forms (all with a focus),
  `QuoteForm` and `MemeForm` (without one: those images are drawn uncropped)
  and, compact and without an owner, each `CastEditor` row. No image field is
  typed by hand anywhere), `FocusPicker` (the modal behind Adjust position &
  zoom, in `LibraryModal`'s chrome: the whole image, uncropped, with a marker
  on the focal point; a click or a drag on the image moves it, and the arrow
  keys nudge it by 1% - 10% with Shift - while the marker has focus. Under
  it, a **Zoom** slider (1 to 4 in steps of 0.05), **Zoom out** / **Zoom in**
  buttons (steps of 0.25) and **Fit whole image**, which zooms fully out to
  the letterboxed whole picture. Fit is the step below zoom 1: Zoom out at 1
  fits, and Zoom in or moving the slider leaves fit at zoom 1. Beside it,
  live previews of the image in a 2:3 card and a square, drawn through
  `focusStyle` so they show the zoom and the fit as every page will.
  **Reset to centre** (point, zoom and fit), **Cancel** and **Done**; Done
  hands back the stored string, or null for the centre at zoom 1, through
  `formatFocus`; Escape or the backdrop cancels).
