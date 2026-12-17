# /modify (`Modify.jsx`)

Last verified: 2026-12-16

Behaviour: [P1](../../business-logic/P1-add-modify-delete.md#modify-page), [P1](../../business-logic/P1-add-modify-delete.md#add-and-modify-pages).

Same tab bar and the same per-type forms (`pages/modify-tabs/*`), plus
**Fav 3x3** (`Fav3x3ModifyTab.jsx`: the favourite grids of
`config/favoriteGrids.js`, under two headings as on the statistics page -
**Favourite Media**, nine grids and eleven for a session that can see h-game,
then **Favourite Entity**, the ten studio and people grids - each stored as a
`type_slots` map on the row it holds — a franchise, a series, an entry, a
studio or a person; see
[frontend/pages/statistics.md](../pages/statistics.md#statistics--statistics--completions--completions)).
Beside each grid a ranked list of its nine slots reorders it: a row dragged
onto another slot **swaps** the two (`swapSlots`; nothing else moves, and an
empty slot simply takes the row), ArrowUp / ArrowDown on a focused row swaps
it with its neighbour, and each grid has its own drag context, so a row can
only land in its own grid. The swap is a draft until **Save Grid**.

This tab is the only place a slot is set: the franchise and series forms
carry no slot field. What a group form still owns is the cover a grid
borrows — the franchise form's per-type **3x3 Cover** (`type_covers`) and a
group's `cover_entry_id`. The franchise form's Main Cover and 3x3 Cover
pickers, and its Rewatch toggles, offer the franchise's media entries of all
twelve types; a gated type's only to a session that can see the type. Clicking a card opens the picker, which assigns a
row or clears the slot; a filled card and a filled ranked row also carry a
**×** that empties the slot directly, without opening the picker or starting
a drag. Save then PATCHes every row whose slot in that grid changed — a
removed row is written back with the grid's key dropped from its
`type_slots` (`null` when no key is left), the other grids' keys untouched.
The 3×3 has a fixed width, so a grid with nothing in it still shows nine
full-size empty slots to click. A studio or person row is saved through its
own `PATCH /api/studio/{id}` / `PATCH /api/person/{id}`, the only writer of
those tables' `type_slots`; the tab fetches the two lists with the rest
(`MODIFY_TAB_LISTS.fav3x3`, `ENTITY_LIST_TYPES` in `useEntryLists`).

- **Data loading** is `hooks/useEntryLists.js`, as on `/add`: collections,
  franchises and series eagerly, the media lists per tab. The three
  grouping-tier tabs are the ones that read more than their own — **franchise**
  pulls the eight lists that are neither game, h-comic, h-game nor hentai for
  its ribbon, **series** the seven (a series never lists anime movies), and
  **fav3x3** every list but h-comic and hentai, because two of its grids hold
  game rows, two hold h-game rows and none holds an h-comic or a hentai.
  `config/adminEntryLists.js` holds the map; games, h-comics, h-games and
  hentai appear in no tier ribbon. The two
  h-game grids are drawn only for a session that can see the type
  (`visibleFavoriteGrids`).
- **Finding a row.** A search box over that tab's list, or a deep link
  `/modify?id=<system_id>[&type=<type>]` used by the dashboard cards and
  detail-page "Quick Edit" buttons. The deep-link effect runs once on mount,
  and is the one path that may fetch a list the visible tab does not: a link
  naming its type costs that one list, and only if the id is not in it does it
  fall back to searching anime, collection, franchise, series and anime movie
  in that order. A link naming `type=character`, `type=person`,
  `type=studio` or `type=publisher` — the four entity detail pages' Quick
  edit — (`ENTITY_DEEP_LINK_TYPES` in `config/adminEntryLists.js`, which also lists
  `identity`, opened by the Identity tab's own links) fetches no
  list:
  the page opens on that tab from the first paint and hands the id to it as
  `initialId`, and the tab loads that record's editor itself. The id is handed
  over once — switching tabs drops it, so coming back shows the picker.
- **Opening a row** seeds the form (`<type>ToForm(...)`), then loads its
  credits/tags (`GET /api/credits/<type>/<id>`) and content labels. A late
  credits response for a row that is no longer open is ignored (request
  counter), and the label picker clears the previous selection before
  fetching, so a slow or failed fetch can never save one entry's credits or
  labels onto another.
- **待補充 Needs Work.** In the marks section, for the twelve
  media types and the three tiers (`NEEDS_WORK_OWNER_TYPES` in
  `lib/needsWork.js`) and a `manage.requests` holder only:
  `NeedsWorkAddField`, the field Add draws - a checkbox labelled just
  **待補充** and, once ticked, the note field (`NeedsWorkNoteInput`: the
  common notes as chips and as its only suggestions). It is a field of the
  form: seeded from the stored mark when the record opens
  (`GET /api/needs-work/<owner_type>/<id>`, drawn once that has answered),
  written by **Save** in the save's one request as `needs_work` - set with
  its note, or cleared - and only when the form changed it. Ticking or
  typing writes nothing. See [/needs-work](inboxes.md#needs-work-needsworkjsx).
- **Data completeness.** In the marks section, for the twelve media types
  (`CompletenessTier.jsx`): the eyebrow **Data completeness**, the tier the
  media entry would reach on Save as a chip followed by "on Save", and a line
  naming the next tier up and the fields it still needs ("Sufficient needs
  MAL Link, Cast"); nothing once Complete. A date holding only a year or a
  year and month is named with "(no day)" ("Complete needs Release Date JP
  (no day)"). `hooks/useCompleteness.js` reads
  the stored tier and marks on opening the media entry
  (`GET /api/completeness/<type>/<id>`) and, 400 ms after the form or the
  marks last changed, asks for the tier the form would reach
  (`POST .../preview`, the form read by `lib/completeness.js` for the keys
  the answer names), so the field tables stay on the server. The editor card
  sits inside a `CompletenessProvider`
  (`contexts/CompletenessContext.jsx`), and every field of the type's table
  that applies to the media entry and holds no value draws a **Does not
  exist** button beside its label (`MarkButton`, `components/forms/FieldMark.jsx`):
  a `Field` given a `markKey`, the Cast and Units blocks (`MarkableBlock`),
  and the Main Sources and Reference Sources labels in `SourcesEditor`. A
  field whose condition is not met, or that holds a value, draws none - but
  a date short of a day is not a value, so it draws a **No day** button.
  Pressed, the field shows "<label> — does not exist", dashed and greyed, in
  place of its input, and the button reads **Unmark**; a date short of a day
  keeps its input and says "Day does not exist" beneath it. Anime's Season / Part
  is one field, marked from Season. The marks are the form's until **Save**:
  `finishEntrySave` PUTs them (`PUT /api/completeness/<type>/<id>/marks`)
  after the media entry's save and before the enrichment, and re-reads the tier after a Save & Replace. A failed marks
  write leaves the media entry saved and says so in a warning toast. Add has
  no provider, so no button and no tier.
- **Other entries in this franchise.** Between the marks section and the
  editor card, a media entry
  in a franchise gets a ribbon of that franchise's other entries of the same
  type, grouped by series (a "No Series" group last), each a chip that opens
  its editor. Every media type draws it with `FranchiseRibbon`
  (`components/forms/`); `Modify.jsx` picks the list, the franchise and the
  chip badge per type, from the open form, so re-picking the franchise
  updates the ribbon at once. A movie in a catch-all franchise
  (`isCatchAllMovieFranchise`) gets none: its "siblings" are unrelated films.
- **Save.** The checks Add runs come first, each a warning toast with
  nothing sent: a name ([Every entry needs a
  name](add.md#every-entry-needs-a-name)), a franchise picked or typed
  ("Franchise is required."), the cast's identity rows, the exclusive
  source, the counts. Then the duplicate warning, the content-label confirm
  (below) and the new-character question (`useCastCreate`, as on Add), then
  the franchise and series creation. Then **one** `PUT` - every media entry
  type, through `entrySaveBody` (`lib/entrySave.js`): the form's columns,
  its `credits` and `tags`, its `cast` on the types with one, `needs_work`
  when the form changed it, and `content_labels` once the picker has loaded
  them. The server writes all of it in one commit, the labels last, and
  fetches nothing; any refusal is one error toast and nothing is saved.
  `PATCH` is not used here: it stays for the tracker, the detail pages'
  inline edits and the Seasonal page's bulk edits. Then `finishEntrySave`:
  the Does not exist marks, the pickers' values fetched again (so a value
  or person the save created is offered), and with **Save & Replace**
  enrichment via `lib/enrich.js` (`enrichEntry`, the single-entry Replace,
  then a re-read), after which the page shows the *enriched* row (not the
  pre-enrichment one).
- **Save, or Save & Replace.** Every media entry type (`REPLACE_ON_SAVE`, all
  twelve) shows two buttons. **Save & Replace** is the form's submit button,
  so it is also what Enter in a field does: the save above, Replace included.
  Its toast is green "<Type> updated and enriched successfully." on
  success, the server's "<name> saved, but: <reasons>" in yellow on a
  warning, and "Saved, but autofill failed: <message> - run Autofill later."
  in yellow on an error; the edit is saved in every case. **Save** runs the
  same save without Replace - no `lib/enrich.js` call - so nothing external
  touches the edit, and the toast says "<Type> updated successfully."
  (`saveToast`). A plain Save therefore derives no id from a link and runs
  no post-processing or system-option sync; Save & Replace, Fill and Replace
  do. Collections, franchises and series have one **Save Changes** button;
  the studio, publisher, person and character tabs have **Save** and **Save
  & Replace** (below).
- **Collection, franchise and series.** Modify runs Add's checks - one of the
  tier's names, and on a series a franchise picked or typed - then the
  duplicate warning against the tier's others, the content-label confirm,
  and the franchise editor's typed collection (or the series' typed
  franchise, its dialog prefilled from the series' names) through the match
  check and the create dialog. Then one `PUT` (`groupSaveBody`) carrying the
  group, the editor's `rating` and expectation (only what changed), the
  `needs_work` mark when it changed and `content_labels`; a refusal is a 422
  with a plain message, anything else a plain 500. A series' save stamps its
  last-modified time. The toast is "<Tier> updated successfully."
- **Labels go last because a label can hide the record from the session
  that saves it.** An admin is narrowed by their active access mode like
  anyone else, and a hidden record answers 404. The server writes the labels
  last inside the save's commit, so nothing in the save is refused for it;
  after the save, `afterLabelledSave` reads the media entry once more
  (below).
- **The label picker and the Label field move together**, on the nine
  types with that field, because the server keeps a label and its tag in step
  (NSFW `nsfw`, 輕微色情 `ecchi`, 擦邊肉番 `erotica`). Ticking a label adds its
  tag at the end of the field and unticking removes it; adding one of the
  three tags ticks its label, with the `nsfw` rule on both sides - 輕微色情
  alone brings NSFW. Removing the NSFW chip while 輕微色情 or 擦邊肉番 stays
  is refused with a toast, as the picker locks NSFW. Other tags keep their
  place. `hooks/useLabelTagSync.js` does it for both pages: `editLabels` takes
  a tick, `syncUpdater` wraps the tab's field updater, so TagReplace's edits
  sync too. On Add, switching tabs or the reset after a create sets the
  picker from the open tab's tags. On Modify, the form takes the labels it
  sent as the loaded set and re-reads the credits after the save, because
  the label write can rewrite the tags; a tick leaves the field alone if the credits
  never loaded, so a save cannot wipe tags it did not read.
- **Adding a label asks first.** When the ticked set holds a label the entry
  (or franchise) did not carry when it was opened — `labelsAdded` against the
  set the picker reported through `onLoaded` — Save asks for confirmation
  before anything is written. It cannot say whether the admin's *own* mode
  will lose the entry: `/api/auth/me` deliberately does not publish which
  labels a mode carries. So after the save, the page reads the
  media entry once more (`entryHiddenFromSession`); a 404 there means the save hid
  it, and the page says so, naming the active mode, and closes the editor.
  Any other failure of that read is not taken as hidden.
- **Game tab.** `GameModifyTab.jsx` renders `GameAddTab`'s exported
  `GameLineageFields` and `GameFormBody`, like every media tab (see "Entry
  form layout" under /add); besides the entry's id it passes `excludeGameId`,
  which drops the row being edited from its own Base Game picker. The Modify
  tab has **no IGDB search box** — identification happens once, on Add — and
  it saves with `PUT /api/game/{id}`, as above.
- **H-Comic tab.** `HComicModifyTab.jsx` renders `HComicAddTab`'s exported
  `HComicRegionField`, `HComicLineageFields` and `HComicFormBody`, the game
  pattern. It loads the cast like the other cast-carrying tabs, and saves with
  the one `PUT /api/h-comic/{id}` - credits, cast and labels inside it - then
  the enrichment on Save & Replace.
  `hComicToForm` carries the row's `animation_status_source`: while it is
  `"derived"` (a hentai adapts the entry) the form shows the animation status
  as a disabled, read-only input with the hint "Derived from a linked hentai
  adaptation - remove the relation to set it by hand", and
  `hComicFieldsPayload` leaves the field out of the save, since the server
  refuses (422) any other value. A hand-set status is an ordinary select.
- **H-Game tab.** `HGameModifyTab.jsx` renders `HGameAddTab`'s exported
  `HGameLineageFields` and `HGameFormBody`, the game pattern, with the row
  being edited left out of its own Base Game picker. `hGameToForm` keeps an
  unrecorded list `null` rather than `[]`. No IGDB box, as on Game; it saves
  with the one `PUT /api/h-game/{id}` - credits and labels inside it - then
  the enrichment on Save & Replace.
- **Hentai tab.** `HentaiModifyTab.jsx` renders `HentaiAddTab`'s exported
  `HentaiLineageFields` and `HentaiFormBody`, the game pattern. `hentaiToForm` seeds the columns and the credit and genre fields
  arrive through `loadCreditsIntoForm`; a new franchise typed there is created
  as `Hentai`. It saves with the one `PUT /api/hentai/{id}` - credits, cast
  and labels inside it - then the enrichment on Save & Replace.
- **Structured Notes.** Every media type's tab ends with the entry's notes
  page (`<Type>Notes`) under a **Structured Notes** header, below the form
  body, with the whole open row as the owner, so the KR-only 亮點 Highlights
  appears on a KR h-comic alone. Remarks are written there, in the Notes
  card, like every list section. Highlights groups show in their stored
  order; reordering them is the detail page's.
- **Franchise / Series tabs** also expose the plan-next / rewatch toggles
  (`PlanKindToggles`) and size-group overrides (`SizeGroupControls`). The
  Franchise tab ends with the detail page's **Related franchises** box and
  the Series tab with its **Related series** box (`RelatedRecords` with
  `onChange`), a part of the form: it opens straight into editing with no
  buttons of its own, its changes are held on the page, and the record's
  Save sends the whole list as `related` in its one `PUT` (an "Also related
  to" tick goes once per pair). Leaving without saving drops them; nothing
  is sent when the box was left as it was. The Plan Next and Rewatch
  toggles still save on their own.
- **The viewer's own rating.** The Collection, Franchise and Series tabs draw
  **My Rating** and **Expectation** under Other Information for a viewer who
  keeps a list, as on `/add`; the Person, Character, Studio and Publisher
  tabs draw **My Rating** alone. `collectionToForm`, `franchiseToForm` and
  `seriesToForm` seed them from the row's `my_rating` and its tier's
  `*_expectation`, and the four entity tabs' `*ToForm` from the record's
  `my_rating`. The record's own save carries them, under `rating`, with only
  the keys that differ from the stored row (`ratingSaveExtra` in
  `lib/recordRating.js` over `myRatingChanges`; a cleared value is `null`;
  an entity diffs against the record as last loaded or saved) - none, no
  key - and the server writes them in the record's commit and answers the
  record with the stored rating, which the form reloads from. Nothing goes
  to `/api/me/ratings`. The Identity tab is the exception: its rating is a
  `PUT /api/me/ratings/identity/<id>` after the identity's own save
  (`useFormRatingSaver`), and a failed one leaves the identity saved and
  toasts "Identity saved, but your rating did not save."
- **An entity's notes.** Every entity editor - studio, publisher, person,
  character, identity - ends with the entity's **Structured Notes**
  (`EntityModifyNotes`): the same `NotesTemplate` block its detail page
  draws, owner type the entity's, holding its 備註 Remark list, 個人筆記
  Personal Notes and 資源 Resources. It sits in a card of its own **outside**
  the editor's `<form>` - each row saves as it is edited, never with Save
  Changes - and is keyed on the record, so opening another never shows the
  last one's rows. The Add tabs have none: an unsaved record has no notes.
