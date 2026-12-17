# /modify (`Modify.jsx`)

Last verified: 2026-12-16

Rules: [P1](../../business-logic/P1-add-modify-delete.md#modify-page); what the
server does inside a save: [D5](../../business-logic/D5-saves.md#media-save-modify).

Same tab bar and the same per-type forms as [/add](add.md)
(`pages/modify-tabs/*`), plus **Fav 3x3**. The studio, publisher, person,
character and identity tabs are in
[Modify page: entity tabs](modify-entity-tabs.md); the option and alias tabs in
[system option and alias tabs](add-system-tabs.md).

## Finding a record

A search box over that tab's list, or a deep link
`/modify?id=<system_id>[&type=<type>]`, used by the dashboard cards and the
detail pages' "Quick Edit" buttons.

- The deep link is read once, on mount, and is the one path that may fetch a
  list the visible tab does not. A link naming its type costs that one list;
  only if the id is not in it does the page search anime, collection,
  franchise, series and anime movie, in that order.
- A link naming `type=character`, `type=person`, `type=studio` or
  `type=publisher` — the four entity detail pages' Quick edit —
  (`ENTITY_DEEP_LINK_TYPES` in `config/adminEntryLists.js`, which also lists
  `identity`, opened by the Identity tab's own links) fetches no list: the page
  opens on that tab, which loads the record's editor itself. The id is handed
  over once — switching tabs drops it, so coming back shows the picker.

## Data loading

`hooks/useEntryLists.js`, as on [/add](add.md#data-loading): collections,
franchises and series eagerly, the media lists per tab
(`config/adminEntryLists.js` holds the map). Three tabs read more than their
own:

| Tab | Lists |
| --- | --- |
| franchise | the eight that are neither game, h-comic, h-game nor hentai, for its ribbon |
| series | seven (a series never lists anime movies) |
| fav3x3 | every list but h-comic and hentai: two of its grids hold game rows, two hold h-game rows, none holds an h-comic or a hentai |

Games, h-comics, h-games and hentai appear in no tier ribbon.

## Opening a record

Opening a row seeds the form (`<type>ToForm(...)`), then loads its credits and
tags (`GET /api/credits/<type>/<id>`) and its content labels. An answer that
arrives for a row no longer open is ignored, and the label picker clears the
previous selection before fetching, so a slow or failed fetch can never save
one record's credits or labels onto another.

**Other entries in this franchise.** Between the marks section and the editor
card, a media entry in a franchise gets a ribbon of that franchise's other
media entries of the same type, grouped by series (a "No Series" group last),
each a chip that opens its editor (`FranchiseRibbon`, `components/forms/`). It
follows the open form, so re-picking the franchise updates it at once. A movie
in a catch-all franchise (`isCatchAllMovieFranchise`) gets none: its "siblings"
are unrelated films.

## Save and Save & Replace

Every media entry type (`REPLACE_ON_SAVE`, all twelve) shows two buttons.

- **Save & Replace** is the form's submit button, so it is also what Enter in a
  field does: the save below, then the enrichment (`enrichEntry` in
  `lib/enrich.js`, the single-entry Replace, then a re-read), after which the
  page shows the enriched row. Its toasts are those of
  [Add's enrichment](add-saving.md#submit), the green one reading "<Type>
  updated and enriched successfully."; the edit is saved in every case.
- **Save** runs the same save without Replace, so nothing external touches the
  edit, and the toast says "<Type> updated successfully." (`saveToast`). What
  the server derives without a fetch - ids read from links, post-processing,
  built-in orders - runs on both
  ([D5](../../business-logic/D5-saves.md#every-save)).

Collections, franchises and series have one **Save Changes** button; the
studio, publisher, person and character tabs have
[**Save** and **Save & Replace**](modify-entity-tabs.md) of their own.

The save, in order:

1. The checks Add runs, each a warning toast with nothing sent: a name
   ([Every entry needs a name](add.md#every-entry-needs-a-name)), a franchise
   picked or typed ("Franchise is required."), the cast's identity rows, the
   exclusive source, the counts.
2. [The duplicate warning](add-saving.md#the-duplicate-warning), the
   content-label confirm (below), [the new-character
   question](add-saving.md#new-characters-in-the-cast), then [the franchise and
   series creation](add-saving.md#creating-the-missing-franchise-and-series).
3. **One** `PUT`, through `entrySaveBody` (`lib/entrySave.js`): the form's
   columns, its `credits` and `tags`, its `cast` on the types with one,
   `needs_work` when the form changed it, and `content_labels` once the picker
   has loaded them. The server writes all of it in one commit, the labels last,
   and fetches nothing; any refusal is one error toast and nothing is saved.
   `PATCH` is not used here: it stays for the tracker, the detail pages' inline
   edits and the Seasonal page's bulk edits.
4. The Does not exist marks, then the enrichment on Save & Replace. The
   pickers' values are fetched again, so a value or person the save created is
   offered.

## Collection, franchise and series

Modify runs Add's checks - one of the tier's names, and on a series a franchise
picked or typed - then the duplicate warning against the tier's others, the
content-label confirm, and the franchise editor's typed collection (or the
series' typed franchise, its dialog prefilled from the series' names) through
the match check and the create dialog.

Then one `PUT` (`groupSaveBody`) carries the group, the editor's `rating` and
expectation (only what changed), the `needs_work` mark when it changed and
`content_labels`; a refusal is a 422 with a plain message, anything else a
plain 500. A series' save stamps its last-modified time. The toast is "<Tier>
updated successfully."

The Franchise and Series tabs also hold:

- the **Plan Next** and **Rewatch** toggles (`PlanKindToggles`), which save on
  their own, and the size-group overrides (`SizeGroupControls`);
- the covers. The franchise form's Main Cover and per-type **3x3 Cover**
  (`type_covers`) pickers, and its Rewatch toggles, offer the franchise's media
  entries of all twelve types; a gated type's only to a session that can see
  the type. A group's `cover_entry_id` is the cover its Fav 3x3 card borrows;
- at the end, the detail page's **Related franchises** or **Related series**
  box (`RelatedRecords`), as a part of the form: it opens straight into editing
  with no buttons of its own, and the record's Save sends the whole list as
  `related` in its one `PUT` (an "Also related to" tick goes once per pair).
  Leaving without saving drops the changes; nothing is sent when the box was
  left as it was.

## Content labels

**Labels go last because a label can hide the record from the session that
saves it.** An admin is narrowed by their active access mode like anyone else,
and a hidden record answers 404. The server writes the labels last inside the
save's commit, so nothing in the save is refused for it.

**Adding a label asks first.** When the ticked set holds a label the record did
not carry when it was opened (`labelsAdded`), Save asks for confirmation before
anything is written. It cannot say whether the admin's *own* mode will lose the
record: `/api/auth/me` deliberately does not publish which labels a mode
carries. So after the save the page reads the media entry once more
(`entryHiddenFromSession`); a 404 there means the save hid it, and the page
says so, naming the active mode, and closes the editor. Any other failure of
that read is not taken as hidden.

**The label picker and the Label field move together**, on the nine types with
that field, because the server keeps a label and its tag in step
([R9](../../business-logic/R09-labels-and-gated-types.md)): NSFW `nsfw`,
輕微色情 `ecchi`, 擦邊肉番 `erotica`. `hooks/useLabelTagSync.js` does it for
both pages.

- Ticking a label adds its tag at the end of the field, and unticking removes
  it. Other tags keep their place.
- Adding one of the three tags ticks its label, with the `nsfw` rule on both
  sides - 輕微色情 alone brings NSFW. Removing the NSFW chip while 輕微色情 or
  擦邊肉番 stays is refused with a toast, as the picker locks NSFW.
- The tag replace picker's edits sync too.
- On Add, switching tabs or the reset after a create sets the picker from the
  open tab's tags.
- On Modify the credits are read again after the save, because the label write
  can rewrite the tags. A tick leaves the field alone if the credits never
  loaded, so a save cannot wipe tags it did not read.

## 待補充 Needs Work

In the marks section, for the twelve media types and the three tiers
(`NEEDS_WORK_OWNER_TYPES` in `lib/needsWork.js`) and a `manage.requests` holder
only: [the field Add draws](add-saving.md#待補充-needs-work).

It is seeded from the stored mark when the record opens
(`GET /api/needs-work/<owner_type>/<id>`, drawn once that has answered) and
written by **Save**, in the save's one request as `needs_work` - set with its
note, or cleared - and only when the form changed it. Ticking or typing writes
nothing. Every mark is listed on
[/needs-work](inboxes.md#needs-work-needsworkjsx).

## Data completeness

In the marks section, for the twelve media types (`CompletenessTier.jsx`); the
tiers, the fields and the mark's rules are
[R3](../../business-logic/R03-data-completeness.md). Add has neither the tier
nor the buttons.

**The tier.** The eyebrow **Data completeness**, the tier the media entry would
reach on Save as a chip followed by "on Save", and a line naming the next tier
up and the fields it still needs ("Sufficient needs MAL Link, Cast"); nothing
once Complete. A date holding only a year or a year and month is named with
"(no day)" ("Complete needs Release Date JP (no day)").
`hooks/useCompleteness.js` reads the stored tier and marks on opening
(`GET /api/completeness/<type>/<id>`) and asks for the tier the edited form
would reach (`POST .../preview`), so the field tables stay on the server.

**The marks.** Every field of the type's table that applies to the media entry
and holds no value draws a **Does not exist** button beside its label
(`components/forms/FieldMark.jsx`; a `Field` with a `markKey`, the Cast and
Units blocks, and the Main Sources and Reference Sources labels).

- A field whose condition is not met, or that holds a value, draws none - but a
  date short of a day is not a value, so it draws a **No day** button.
- Pressed, the field shows "<label> — does not exist", dashed and greyed, in
  place of its input, and the button reads **Unmark**; a date short of a day
  keeps its input and says "Day does not exist" beneath it.
- Anime's Season / Part is one field, marked from Season.
- The marks are the form's until **Save**, which sends them
  (`PUT /api/completeness/<type>/<id>/marks`) after the media entry's save and
  before the enrichment; the tier is read again after a Save & Replace. A
  failed marks write leaves the media entry saved and says so in a warning
  toast.

## The viewer's own rating

Which tabs draw it is in
[Add page: saving](add-saving.md#the-viewers-own-rating). Here it is seeded
from the row's `my_rating` (and a tier's `*_expectation`). The record's own
save carries it under `rating`, with only the keys that differ from the stored
row (`ratingSaveExtra` in `lib/recordRating.js`; a cleared value is `null`) -
none, no key - and the server writes them in the record's commit and answers
the record with the stored rating, which the form reloads from. Nothing goes to
`/api/me/ratings`, except the Identity tab's, sent after the identity's own
save as on Add, with the same toast when it fails.

## Structured Notes

Every media type's tab ends with the entry's notes page (`<Type>Notes`) under a
**Structured Notes** header, below the form body, with the whole open row as
the owner, so the KR-only 亮點 Highlights appears on a KR h-comic alone.
Remarks are written there, in the Notes card, like every list section.
Highlights groups show in their stored order; reordering them is the detail
page's. Game's and h-game's Not needed marks are saved by the page's Save
([P2](../../business-logic/P2-editors.md)).

**An entity's notes.** Every entity editor - studio, publisher, person,
character, identity - ends with the entity's **Structured Notes**
(`EntityModifyNotes`): the same `NotesTemplate` block its detail page draws,
holding its 備註 Remark list, 個人筆記 Personal Notes and 資源 Resources. It
sits in a card of its own, outside the editor's form: each row saves as it is
edited, never with Save Changes. The Add tabs have none: an unsaved record has
no notes.

## Game, H-Comic, H-Game and Hentai tabs

Each renders its Add tab's exported parts, like every media tab
([Entry form layout](add.md#entry-form-layout)); what those parts hold is in
[Add page: media tabs](add-media-tabs.md). On Modify:

- **Game and H-Game** leave the row being edited out of its own Base Game
  picker, and have **no IGDB search box** — identification happens once, on
  Add. `hGameToForm` keeps an unrecorded list `null` rather than `[]`.
- **H-Comic**: while the row's `animation_status_source` is `"derived"` (a
  hentai adapts the entry) the form shows the animation status as a disabled,
  read-only input with the hint "Derived from a linked hentai adaptation -
  remove the relation to set it by hand", and `hComicFieldsPayload` leaves the
  field out of the save, since the server refuses (422) any other value. A
  hand-set status is an ordinary select.
- **Hentai**: a new franchise typed there is created as `Hentai`.

## Fav 3x3

`Fav3x3ModifyTab.jsx` is the only place a favourite slot is set: the franchise
and series forms carry no slot field. Its grids are `config/favoriteGrids.js`,
under two headings as on [the statistics
page](../pages/statistics.md#statistics--statistics--completions--completions):
**Favourite Media**, nine grids and eleven for a session that can see h-game
(`visibleFavoriteGrids`), then **Favourite Entity**, the ten studio and people
grids.

- Each grid is stored as a `type_slots` map on the row it holds — a franchise, a
  series, an entry, a studio or a person.
- Clicking a card opens the picker, which assigns a row or clears the slot. A
  filled card and a filled ranked row also carry a **×** that empties the slot
  directly. A grid with nothing in it still shows nine empty slots to click.
- Beside each grid a ranked list of its nine slots reorders it: a row dragged
  onto another slot **swaps** the two (nothing else moves, and an empty slot
  simply takes the row), and ArrowUp / ArrowDown on a focused row swaps it with
  its neighbour. A row can only land in its own grid.
- Nothing is written until **Save Grid**, which PATCHes every row whose slot in
  that grid changed. A removed row is written back with the grid's key dropped
  from its `type_slots` (`null` when no key is left), the other grids' keys
  untouched. A studio or person row is saved through its own
  `PATCH /api/studio/{id}` / `PATCH /api/person/{id}`, the only writer of those
  tables' `type_slots`.
