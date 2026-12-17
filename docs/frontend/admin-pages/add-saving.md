# Add page: saving

Last verified: 2026-12-16

**Franchise / series pickers.** `ComboBox` over the loaded lists, narrowed to
the type's franchises (`FamilyLineageFields`; the rule per type is in
[P1](../../business-logic/P1-add-modify-delete.md#franchise-required-and-which-franchises-the-picker-lists-media-entries)); the Series picker offers only the
series under an offered franchise, or under the picked one, or none while a
new franchise is typed; a series picked with the franchise blank fills the
franchise with its parent. Both pages build
one series list with `seriesPickerItems` and hand it to every tab;
`ComboBox.onSelect` receives `(id, label)`. Text typed that matches no
existing group is kept, and the save creates the group before it writes the
entry.

**The duplicate warning.** Every media type's Add save and Modify save asks
`useDuplicateWarning` (`hooks/useDuplicateWarning.jsx`) once the form's own
checks pass and before any franchise or series is created; so do the
Collection, Franchise and Series tabs' Add and Modify saves. It posts the
form's name columns (`config/namingConfigs.js`) to `POST
/api/<type>/name-matches` (a group's to `POST /api/<tier>/name-matches`),
which answers the other records of the type or tier sharing any name with
them - each Alt piece a name of its own, case, width, spaces and punctuation
ignored, nothing else compared; Modify sends the record's own `system_id` so
it never matches itself. No match saves straight on. A match shows
`DuplicateWarningModal` ("Potential Duplicate"): each match with its
franchise and season (a series with its franchise), and **Proceed Anyway**
or **Cancel**. Cancel stops the save with nothing written; Proceed Anyway
carries on as though nothing had matched. A check that fails lets the save
go on: the warning only asks. The rule is
[R2](../../business-logic/R02-duplicates-and-uniqueness.md#duplicate-warning-on-add-and-modify).

**Creating the missing franchise and series.** Every media type's Add save
and Modify save, the Series tab's Add and Modify saves (for their franchise)
and the Franchise tab's (for its collection) go through `useGroupQuickCreate`
(`hooks/useGroupQuickCreate.jsx`). For each collection, franchise or series
the form names by typing rather than picking, in that order:

1. **The match check.** The new group's names are posted to `POST
   /api/<tier>/name-matches`. A franchise match counts only when it is of
   the new franchise's family (`franchiseMatchesOfFamily`; a franchise with
   no implied type - the Series tab's - keeps every match); a series match
   only when it sits under the franchise the series goes under
   (`seriesMatchesUnder`), so a series under a franchise this save just
   created has none. A check that fails counts as no match.
2. **On a match**, `GroupMatchModal` ("Existing franchise", …) lists each
   match - a franchise with its type, a series with its franchise - and
   asks: **Use existing** (one button per match) points the form at that
   group and creates nothing; **Create new** goes on to step 3; **Cancel**
   stops the save.
3. **The create dialog**, `GroupCreateModal` ("Create new franchise",
   "Create new series", "Create new collection"), confirms the group and
   creates it.

When both a franchise and a series are new, the franchise's questions come
first and the series' only after the franchise is settled. A new franchise
with an existing series is refused before anything is asked ("That series
belongs to another franchise"). The create dialog:

- **The names that will be used, editable.** Each dialog shows its group's
  five name fields (EN, CN, Roman, JP, Alt), filled from the record's names
  (`entryGroupNames`, `lib/groupQuickCreate.js`): a franchise and a series
  from all five of the media entry's names, the Series tab's franchise from
  the series' names, the Franchise tab's collection from the franchise's.
  A name the type does not carry starts blank. Confirm stays disabled while
  the group has no name at all; names are trimmed and a blank one is sent as
  `null`. The dialog also quotes the text typed in the picker.
- **The franchise's types.** The type the media type implies (Anime for anime,
  Anime Movie for anime movie, Manga, Book, TV, Movie, Cartoon, Comic, Game, H-Comic,
  H-Game, Hentai) is ticked and cannot be unticked; any other franchise type
  of the same family may be ticked as well (`offeredFranchiseTypes`), since
  the server refuses a `franchise_type` spanning two families. Gated types
  the session cannot see are not offered. The ticked types are sent
  comma-joined in vocabulary order (`"Anime, Manga"`). The Series tab has no
  implied type: none is ticked, and at least one must be.
- **Confirm** POSTs the group (`/api/collection/`, `/api/franchise/`,
  `/api/series/` - a series under the franchise, the new one when the
  franchise was just created), each its own request ahead of the record's
  save. The record is then saved into them.
- **Cancel** creates nothing, asks nothing more, and the record is not
  saved. **Cancel** on the series, after the franchise was created, keeps
  that franchise and does not save the media entry. A failed create says
  which group failed and stops the save the same way.
- **The form is pointed at each group used or created**: its `franchise_id`
  / `franchise_text` (and `series_id` / `series_text`, `collection_id` /
  `collection_text`) are set to it, so a save that stopped after the
  franchise was created - the series cancelled or failed, or the record's
  own save refused - leaves the picker on that franchise, and saving again
  asks only about the series rather than creating the franchise twice.

**New characters in the cast.** The cast editor creates nothing (see
`CastEditor` in [components.md](../components.md)): a character typed or
imported from MAL that the database lacks is only marked new on its row. Once
the form's checks pass, a save whose cast holds one asks `useCastCreate`
(`hooks/useCastCreate.jsx`), which shows `CastCreateModal`:

- **Quick create** takes each new character as its row holds it - a typed
  name as its CN name, MAL's names and id - with the cast row's remark
  carried over as the character's remark.
- **Fill in details** shows one form per new character - gender, remark and
  the EN, CN, JP and Alt names, starting from what Quick create would send -
  "n of N", **Back** and **Next** (**Create and proceed** on the last), and
  **Quick create the rest**, which finishes from any step with the rest as
  they stand.
- **Cancel** stops the save. Nothing has been created.

Rows naming the same new character (its identity rows) share one answer and
one created character. New identities and seiyuu are never asked about. The
answer rides in the save's `cast`, and the server creates every new
character, identity and seiyuu inside the save; a refused save creates none
of them.

**Submit.** Checks first, each a warning toast with nothing written: an
h-comic's region ("Choose a region first: JP or KR."), at least one name
(`entryHasName` / `entryNameRefusal`, `lib/naming.js`), a franchise picked or
typed ("Franchise is required.", `franchiseMissing` in `lib/entrySave.js`),
the cast's identity rows, and the counts (`lib/progressLimit.js`). The
server refuses the same three with the same words. Then the content-label
confirm, as Modify asks it: with labels picked, "Adding the content label …
hides this entry from every access mode that does not carry it - possibly
the one you are in now. Save anyway?"; then the new-character question
above, the duplicate warning and the franchise and series creation. Then
**one** `POST` (`api/endpoints.js resource(type).create()`) whose body
`entrySaveBody` (`lib/entrySave.js`) builds: the media entry's columns, its
`credits` and `tags`, its `cast` (on the types with one), `cover_image_id`
(the image the `ImagePicker` picked before the media entry existed),
`needs_work` and `content_labels`. The server writes all of it in one commit
- new vocabulary values and typed people and companies created inside it,
the labels last - and fetches nothing; any refusal is one error toast and
nothing is saved. Then, for **every media entry type**, enrichment via
`lib/enrich.js` (`enrichEntry`: `POST /api/data-control/replace/<type>/<id>`,
the detail page's Autofill route, then re-read the media entry), a separate
step after the save, so the sources see the saved credits and a blank credit
field cannot erase what a source writes. The media entry stays saved
whatever the enrichment answers: a success shows "<Type> added
successfully." (`saveToast`); a warning shows the server's "<name> saved,
but: <reasons>" in yellow; an error shows "Saved, but autofill failed:
<message> - run Autofill later." in yellow (`showEnrichToast`). The re-read
row, when there is one, is what the page keeps as the last-added media
entry, and the pickers' values are fetched again so anything the save
created is offered. Content labels and the 待補充 field reset only after a
successful submit; a refused save keeps the form as it was.

**The viewer's own rating.** The Collection, Franchise and Series tabs draw a
**My Rating** select (`MY_RATINGS`) and an **Expectation** select
(`FRANCHISE_EXPECTATIONS`, the one vocabulary all three tiers share), under
Other Information; the Person, Character, Identity, Studio and Publisher tabs draw
**My Rating** alone - an entity has no expectation - in the right-hand column
of a row it shares: beside **Display Name** on a person, beside **Gender** on
a character (`GenderField`'s `beside`), beside **Logo** on a studio and beside
**Offered On** on a publisher, on Add and Modify alike. Both come
from `MyRatingFields`, and only for a viewer who keeps a list
(`useViewScope().ownData`, `self.list`). They are the viewer's own, not
columns of the record. A collection, franchise, series, studio, publisher,
person or character Add carries them under `rating` in its one request
(`ratingSaveExtra`, `lib/recordRating.js`), only the values chosen, and the
server writes them in the record's commit; nothing is sent when none was
chosen. The Identity tab sends its rating once the create has returned the
new id, as `PUT /api/me/ratings/identity/<id>` (`useFormRatingSaver`); if
that PUT fails the identity is still created, and an error toast says
"Identity saved, but your rating did not save."

**Collection, Franchise and Series tabs.** Each needs one of its five names
("At least one <Tier> Name must be provided."). The save is one `POST`
(`groupSaveBody`, `lib/entrySave.js`) carrying the group, `rating`,
`needs_work` and `content_labels`; the server refuses with a 422 and a plain
message, and answers any other failure with a plain 500, never the
database's own error. Before it: the duplicate warning, and on the Franchise
tab a typed collection goes through the match check and the create dialog
above; on the Series tab the parent franchise is picked, or typed - a new
franchise, its dialog prefilled from the series' names - and a blank one is
refused ("Franchise is required."). A success toasts "<Tier> added
successfully."

**待補充 Needs Work.** The twelve media tabs and the three tier tabs
(`NEEDS_WORK_OWNER_TYPES`) draw `NeedsWorkAddField` in the marks section,
between the flags and the content labels, for a `manage.requests` holder
only: a checkbox labelled just **待補充** and, once ticked, the note field (`NeedsWorkNoteInput`, common notes as chips).
Like the content labels it is held on the page (`needsWork`, `{flagged,
note}`), not in a tab's form. Nothing is written while editing: the create's
one request carries it as `needs_work`, and nothing when the box is
unticked. The field resets after a successful save, so the next record does
not inherit it.

**Studio, Publisher and Person tabs: a known name is refused.** The create
refuses a first name (EN, CN, JP, then the first Alt piece) that a studio,
publisher or person of that kind already answers to, ignoring case, width and
spaces: a 422 naming the record, and nothing written. The page shows the
server's words as an error toast and, from `POST /api/<kind>/name-matches`,
an **Already known:** line above the form linking to each record the name
belongs to, until dismissed or the next save. Typing a name into a media
entry's credit field is different: there the save finds the record or
creates it. A character is never refused for its name - character names
recur across unrelated works. Each entity Add carries `rating` and
`image_id` (the logo or photo picked before the record existed) in its one
request.

**Media entry, collection, franchise and series tabs: Merge.** Under a
selected record, **Merge Into Another <type>** (`components/forms/RecordMerge.jsx`)
opens a picker over the same list, offering only what the server accepts:
never the record itself, a franchise only franchises of its own family, a
series only series of its own franchise. The picked target's card follows,
captioned "Survives", above a Confirm Merge row that names both records and
says that an account's row on both keeps the survivor's, that a one-per-record
set both hold (a Needs Work mark; a book's units; a game's or h-game's
choice graph) keeps the survivor's, and on a franchise that its types join
the survivor's.
Confirm sends `POST <type>/{target}/merge` with the selected record as
`source_id` ([R11](../../business-logic/R11-people-characters-credits.md#merging-two-duplicate-records));
a refused merge shows the server's message in the dialog, under the Confirm
Merge row, and as a toast, and a merge that succeeds clears
the selection and reloads the lists.
