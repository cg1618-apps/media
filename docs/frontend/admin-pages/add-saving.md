# Add page: saving

Last verified: 2026-12-16

Rules: [P1](../../business-logic/P1-add-modify-delete.md#add-and-modify-pages);
what the server does inside the save: [D5](../../business-logic/D5-saves.md).

## Franchise and series pickers

`ComboBox` over the loaded lists, narrowed to the type's franchises
(`FamilyLineageFields`). What each box offers and how the two follow each other
is in P1 ([per
type](../../business-logic/P1-add-modify-delete.md#franchise-required-and-which-franchises-the-picker-lists-media-entries),
[the
pickers](../../business-logic/P1-add-modify-delete.md#franchise-and-series-pickers-media-entries-series)).
Both pages build one series list with `seriesPickerItems` and hand it to every
tab; `ComboBox.onSelect` receives `(id, label)`. Text typed that matches no
existing group is kept, and the save creates the group before it writes the
entry.

## The duplicate warning

Every media type's, collection's, franchise's and series' Add and Modify save
asks `useDuplicateWarning` (`hooks/useDuplicateWarning.jsx`) once the form's
own checks pass and before any franchise or series is created. Which names are
compared:
[P1](../../business-logic/P1-add-modify-delete.md#duplicate-warning-media-entries-groups-studio-publisher-person).

- It posts the form's name columns (`config/namingConfigs.js`) to
  `POST /api/<type>/name-matches` (a group's to
  `POST /api/<tier>/name-matches`). Modify sends the record's own `system_id`,
  so it never matches itself.
- No match saves straight on. A match shows `DuplicateWarningModal` ("Potential
  Duplicate"): each match with its franchise and season (a series with its
  franchise), and **Proceed Anyway** or **Cancel**. Cancel stops the save with
  nothing written.
- A check that fails lets the save go on: the warning only asks.

## Creating the missing franchise and series

Every media type's Add and Modify save, the Series tab's (for its franchise)
and the Franchise tab's (for its collection) go through `useGroupQuickCreate`
(`hooks/useGroupQuickCreate.jsx`), for each collection, franchise or series the
form names by typing rather than picking, in that order. When a franchise and a
series are both new, the series' questions come only after the franchise is
settled. A new franchise with an existing series is refused before anything is
asked ("That series belongs to another franchise").

1. **The match check.** The new group's names are posted to
   `POST /api/<tier>/name-matches`. A franchise match counts only when it is of
   the new franchise's family (`franchiseMatchesOfFamily`; the Series tab's
   franchise has no implied type, so it keeps every match). A series match
   counts only when it sits under the franchise the series goes under
   (`seriesMatchesUnder`), so a series under a franchise this save just created
   has none. A check that fails counts as no match.
2. **On a match**, `GroupMatchModal` ("Existing franchise", …) lists each match
   (a franchise with its type, a series with its franchise) and asks: **Use
   existing** (one button per match) points the form at that group and creates
   nothing; **Create new** goes on to step 3; **Cancel** stops the save.
3. **The create dialog**, `GroupCreateModal` ("Create new franchise", "Create
   new series", "Create new collection"), confirms the group and creates it.

### The create dialog

- **Names.** The group's five name fields (EN, CN, Roman, JP, Alt), editable,
  filled from the record's names (`entryGroupNames`,
  `lib/groupQuickCreate.js`): the media entry's, or the series' for the Series
  tab's franchise, or the franchise's for the Franchise tab's collection. A
  name the type does not carry starts blank. Confirm stays disabled while the
  group has no name at all; names are trimmed and a blank one is sent as
  `null`. The dialog also quotes the text typed in the picker.
- **The franchise's types.** The type the media type implies (a TV show's is
  `TV`; every other type's is its own name) is ticked and cannot be unticked;
  any other type of the same family may be ticked as well
  (`offeredFranchiseTypes`), since the server refuses a `franchise_type`
  spanning two families. Gated types the session cannot see are not offered.
  The ticked types are sent comma-joined in vocabulary order
  (`"Anime, Manga"`). The Series tab has no implied type: none is ticked, and
  at least one must be.
- **Confirm** POSTs the group (`/api/collection/`, `/api/franchise/`,
  `/api/series/`), each its own request ahead of the record's save.
- **Cancel** creates nothing, and the record is not saved. Cancel on the
  series, after the franchise was created, keeps that franchise. A failed
  create says which group failed and stops the save the same way.
- **The form is pointed at each group used or created**, so saving again after
  a save that stopped halfway asks only about what is still missing rather than
  creating the franchise twice.

## New characters in the cast

The cast editor creates nothing (see `CastEditor` in
[components/cast.md](../components/cast.md)): a character typed or imported
from MAL that the database lacks is only marked new on its row. Once the form's
checks pass, a save whose cast holds one shows `CastCreateModal`
(`hooks/useCastCreate.jsx`):

- **Quick create** takes each new character as its row holds it - a typed name
  as its CN name, MAL's names and id - with the cast row's remark carried over
  as the character's remark.
- **Fill in details** shows one form per new character - gender, remark and the
  EN, CN, JP and Alt names, starting from what Quick create would send - "n of
  N", **Back** and **Next** (**Create and proceed** on the last), and **Quick
  create the rest**, which finishes from any step with the rest as they stand.
- **Cancel** stops the save. Nothing has been created.

Rows naming the same new character (its identity rows) share one answer and one
created character. New identities and seiyuu are never asked about. The answer
rides in the save's `cast`, and the server creates every new character,
identity and seiyuu inside the save; a refused save creates none of them.

## Submit

In order; each check is a warning toast with nothing written:

1. An h-comic's region ("Choose a region first: JP or KR."), at least one name,
   a franchise picked or typed ("Franchise is required."; both in
   [Every entry needs a name](add.md#every-entry-needs-a-name)), the cast's
   identity rows, the exclusive source, the counts (`lib/progressLimit.js`). The
   server refuses a missing region, name or franchise with the same words.
2. With labels picked, the content-label confirm, as Modify asks it: "Adding
   the content label … hides this entry from every access mode that does not
   carry it - possibly the one you are in now. Save anyway?"
3. The new-character question, the duplicate warning, the franchise and series
   creation.
4. **One** `POST` (`resource(type).create()`) whose body `entrySaveBody`
   (`lib/entrySave.js`) builds: the media entry's columns, its `credits` and
   `tags`, its `cast` (on the types with one), `cover_image_id` (the image
   picked before the media entry existed), `needs_work` and `content_labels`.
   The server writes all of it in one commit and fetches nothing; any refusal
   is one error toast and nothing is saved.
5. Enrichment, for **every media entry type** (`enrichEntry` in
   `lib/enrich.js`): `POST /api/data-control/replace/<type>/<id>`, the detail
   page's Autofill route, then the media entry is read again. It is a separate
   step after the save, so the sources see the saved credits and a blank credit
   field cannot erase what a source writes.

The media entry stays saved whatever the enrichment answers
(`showEnrichToast`): a success shows "<Type> added successfully."; a warning
shows the server's "<name> saved, but: <reasons>" in yellow; an error shows
"Saved, but autofill failed: <message> - run Autofill later." in yellow.

The re-read row, when there is one, is what the page keeps as the last-added
media entry, and the pickers' values are fetched again so anything the save
created is offered. Content labels and the 待補充 field reset only after a
successful submit; a refused save keeps the form as it was.

## The viewer's own rating

Drawn by `MyRatingFields`, only for a viewer who keeps a list
(`useViewScope().ownData`, `self.list`), on Add and Modify alike:

- **Collection, Franchise, Series**: a **My Rating** select (`MY_RATINGS`) and
  an **Expectation** select (`FRANCHISE_EXPECTATIONS`, the one vocabulary all
  three tiers share), under Other Information.
- **Person, Character, Identity, Studio, Publisher**: **My Rating** alone - an
  entity has no expectation - in the right-hand column of a row it shares:
  beside **Display Name** on a person, **Gender** on a character, **Logo** on a
  studio, **Offered On** on a publisher.

They are the viewer's own, not columns of the record. Add carries them under
`rating` in its one request (`ratingSaveExtra`, `lib/recordRating.js`), only
the values chosen, and the server writes them in the record's commit.

The Identity tab is the exception: it sends its rating once the create has
returned the new id, as `PUT /api/me/ratings/identity/<id>`
(`useFormRatingSaver`). If that PUT fails the identity is still created, and an
error toast says "Identity saved, but your rating did not save."

## Collection, Franchise and Series tabs

Each needs one of its five names ("At least one <Tier> Name must be
provided."). On the Series tab the parent franchise is picked or typed, and a
blank one is refused ("Franchise is required.").

After the duplicate warning and any new group, the save is one `POST`
(`groupSaveBody`, `lib/entrySave.js`) carrying the group, `rating`,
`needs_work` and `content_labels`. The server refuses with a 422 and a plain
message, and answers any other failure with a plain 500, never the database's
own error. A success toasts "<Tier> added successfully."

## 待補充 Needs Work

The twelve media tabs and the three tier tabs (`NEEDS_WORK_OWNER_TYPES`) draw
`NeedsWorkAddField` in the marks section, between the flags and the content
labels, for a `manage.requests` holder only: a checkbox labelled just
**待補充** and, once ticked,
[the note field](inboxes.md#the-note-field).

Like the content labels it is held on the page, not in a tab's form. Nothing is
written while editing: the create's one request carries it as `needs_work`, and
nothing when the box is unticked. The field resets after a successful save, so
the next record does not inherit it.

## Studio, Publisher and Person tabs: a known name is refused

The create refuses a name a studio, publisher or person of that kind already
answers to
([R11](../../business-logic/R11-people-characters-credits.md#adding-a-studio-publisher-person-character-or-identity);
which name is asked:
[api](../../api/entity-and-group-routes.md#adding-an-entity)). The page shows the
server's words as an error toast and, from `POST /api/<kind>/name-matches`, an
**Already known:** line above the form linking to each record the name belongs
to, until dismissed or the next save.

Typing a name into a media entry's credit field is different: there the save
finds the record or creates it. A character is never refused for its name -
character names recur across unrelated works.

Each entity Add carries `rating` and `image_id` (the logo or photo picked
before the record existed) in its one request. The save fetches nothing. Once
it answers, the page runs the record's Autofill (`POST /api/<kind>/{id}/autofill`,
`autofillAfterAdd` in `lib/enrich.js`) when the record has a source to ask: a
person a MAL or IMDb id, a character a MAL id, a studio a MAL id or an IGDB id
or link, a publisher an IGDB id or link. The toast (`showEntityAddToast`) is
green "Person appended successfully.", yellow "Person appended, but: <reasons>"
when a source failed, and yellow "Saved, but autofill failed: <message> - run
Autofill later." when the call did.
