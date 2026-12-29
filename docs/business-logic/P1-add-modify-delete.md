# P1. Add, Modify, Delete

## Add page

### Tabs and buttons

- Entries tab: the 12 types; H-Comic, H-Game, Hentai only to a session that can see that type
- Structure tab: Collection, Franchise, Series, Quote, Meme
- Entity tab: Studio, Publisher, Person, Character, Identity
- System tab: System Option (Options, Tags, Common Options), Alias
- Save button "Append Entry" ("Saving..." while running); Identity has "Add Identity", Alias "Save Aliases"; Studio, Publisher, Person, Character grey until a name is typed
- Every form starts from the defaults set on the /defaults page, else the built-in defaults; reset to them after each append

### Flags, 待補充 mark, content labels

- Entry flags (Pin, Plan Next, Redo): on the 12 entry tabs; sent with the create request
- 待補充 (Needs Work) mark: on the 12 entry tabs + Collection, Franchise, Series; saved in the create request (D5)
- Content labels: on the 12 entry tabs + Collection, Franchise, Series; a gated type's own label pre-ticked and locked; the gated labels a media entry's type cannot take hidden; on Franchise, a gated franchise type's label required
- Label tag field and content-label picker mirror each other on the 9 non-gated types

### Filling the form from an existing media entry or an external search (media entries)

- Search existing entry (every entry tab): same type only; fill-only, like the MAL prefill
    - A field ticked for the type on /defaults ("Fill … when choosing an existing entry") takes the picked media entry's value only while the form's field is blank, an empty list, or still at the type's starting default
    - A blank picked value clears nothing
    - Franchise / series / collection picker: id and name filled together, only when both are blank
    - Toast says whether anything was filled
- Result picked from an external search (MAL, TMDB, Open Library, Comic Vine, IGDB)
    - Hentai's MAL search lists Rx titles only, H-Comic's MAL's Hentai genre only; both are refused (404) to a session whose mode hides the type
    - id and link written only where blank; a form already linked to another record of that source → nothing written, "Already linked to … - clear it first"
    - Title written into one name field, only when blank; H-Comic none (no Romaji field)
    - MAL (Anime, Anime Movie, Manga, Book, Hentai, H-Comic): then MAL's data fetched and written into every field blank or still at its default (prefill); a late answer for an earlier pick is dropped; a failed prefill keeps id and link, warns
    - TMDB (Movie, TV Show, Cartoon): resolved to the IMDb id first; no IMDb id → nothing written, "enter the IMDb link by hand"
    - Open Library (Book), Comic Vine (Comic), IGDB (Game, H-Game): id, link, EN name; IGDB also CN / JP names, only where blank
- Restricted-source rows a new entry starts with, per type (editable on /defaults): Anime, Anime Movie Gimy, Anime1; Movie, TV Show, Cartoon Gimy; Manga 漫畫櫃 (電腦版), 漫畫櫃 (手機版), 漫畫人; Comic BatCave; Book, Game none; H-Comic 禁漫天堂 (JP) or 禁漫天堂 + six KR sources (KR); H-Game none; Hentai Hanime1

### Pressing Append Entry (media entries)

1. Cast check (types with a cast): a cast row with no identity picked → refused
2. Exclusive-source check (Anime, Anime Movie): platform must be a Main Source marked Available
    - Picking the exclusive source adds that Main Source marked Available, or marks the one there Available (its link kept); a Does not exist mark on Main Sources is cleared
    - So refused only when that Main Source is then removed or marked otherwise by hand
    - Changing or clearing the exclusive source leaves the Main Sources as they are
3. Type's required fields checked (per-type table below)
4. Content labels added → the confirm, as Modify; then new characters in the cast (Quick create or Fill in details); then the duplicate warning (above); Cancel at any of them stops the save
5. Franchise / series creation dialogs when the typed name is new (above); Cancel stops the save
6. The save runs (D5, Add)
7. Toast: green success; yellow with the source's reason when a source failed or warned; yellow "Saved, but autofill failed: … - run Autofill later." when the route or the re-read failed
8. Form reset; "Added: \<name\>" banner with the entry's notes panel

## Modify page

### Opening a record

- Tabs: Entries (12), Structure (collection, franchise, series), Entity (studio, publisher, person, character, identity), System (system option, alias); Quote, Meme, Fav 3x3; gated tabs only to a session that can see the type
- Title search: any name field, accents and case ignored, first 10 hits; Anime / Anime Movie hits show the franchise's CN name or "Standalone"; series hits their franchise
- "Recently Modified": the 12 most recently updated records
- Deep link ?id=…&type=… opens the editor; no type → looked for across the entry lists; entity links open on their own tab
- Opening an entry
    1. Form filled from the stored row; blank status → the type's default
    2. Credits and tags fetched and merged; fetch failed → warning, those fields left out of the save, not wiped
    3. Cast fetched (types with a cast), ordered by role then position
    4. Content labels loaded
- Form body = the type's Add form, plus Structured Notes (saved on their own); page title = the record's name
- Game, H-Game Structured Notes: each section's Not needed toggle and Mark empty sections not needed, both saved by Save (P2)
- Marks section: flags (saved with the form); 待補充 (saved by Save, in the one request); content labels (saved by Save, last)

### Ribbon of other media entries in the same franchise (media entries)

- "Other entries in this franchise": the other entries of the franchise currently picked in the form, grouped by series; clicking one opens it; changes at once when another franchise is picked
- Badge on each entry: airing type (Anime), game type (Game, H-Game), region (H-Comic)
- Movie: no ribbon for the catch-all film franchises (獨立電影, 影集, Disney, Marvel), matched on CN, EN or Alt name
- No ribbon on the collection, franchise, series editors

### Pressing Save / Save & Replace (media entries)

- Every entry type has both buttons; Save & Replace is the form's default submit (Enter in a field runs Save & Replace)

1. Cast check; exclusive-source check; required fields; duplicate warning (as Add)
2. Content labels added → confirm "Adding the content label … hides this entry from every access mode that does not carry it … Save anyway?"; Cancel stops
3. Franchise / series creation dialogs when the typed name is new (above); Cancel stops the save
4. The save runs (D5, Modify)
5. Tab list updated, form reloaded from the saved (or re-read) row and its credits
6. Toast: Save → "\<Type\> updated successfully."; Save & Replace → "\<Type\> updated and enriched successfully.", or the yellow warnings as Add
7. Media entry now hidden in the current mode by its content labels → "Saved. Its content labels hide it in your current mode" and the editor closes; Label tags re-read

## Add and Modify pages

### Franchise required, and which franchises the picker lists (media entries)

| Media type | Franchise required (Add, Modify) | Picker lists franchises typed |
|---|---|---|
| Anime | Yes | Anime, untyped |
| Anime Movie | Yes | Anime Movie, untyped |
| Movie | Yes | Movie, untyped |
| TV Show | Yes | TV, untyped |
| Cartoon | Yes | Cartoon, untyped |
| Manga | Yes | Manga, untyped |
| Book | Yes | Book, Anime, Manga, untyped |
| Comic | Yes | Comic, untyped |
| Game | Yes | Game, untyped |
| H-Comic | Yes | Any restricted type |
| H-Game | Yes | Any restricted type |
| Hentai | Yes | Any restricted type |

- Franchise box blank → save refused, "Franchise is required"; the server refuses it too (R1)
- Text typed, not picked from the list → a new franchise, whatever the text (confirm dialogs, below)
- Which franchise / series the entry is saved into: R1

### Franchise and series pickers (media entries, series)

- Franchise box: picked from the list → that franchise; typed, not picked → a new franchise, the typed text not used; blank → refused
- Series box: the same, except blank → no series (optional)
- Franchise picked → Series box lists only that franchise's series
- New franchise typed → no existing series offered; a new one can be typed
- Franchise blank → Series box lists the series of every franchise the picker lists; picking one fills in its franchise
- Re-picking or retyping the franchise clears the series
- Save refused when the franchise is new but the series is an existing one ("That series belongs to another franchise"); the server refuses it too (R1)
- Entry counts in the pickers: only entries the viewer can see
- Series tab, parent franchise: the same three cases as a media entry's franchise box, on Add and Modify (picked; typed = new; blank refused)

### New franchise or series typed: confirm dialogs (media entries, series)

- Franchise or series box holding text not picked from the list → a new one is created, whatever the text
- First, the new record's names (the media entry's names) checked against existing franchises of the entry's family (a series: those of the entry's franchise): EN, CN, Roman, JP and each Alt piece, ignoring case
    - Match → pop-up naming the match: Use existing (the form picks it, no dialog) or Create new (the dialog)
    - No match → the dialog
- Both new: franchise dialog first, then series dialog; series created under the new franchise
- Franchise dialog: five name fields prefilled from the entry's names (not the typed text); the entry's media type ticked and locked; other types of the same family the viewer can see may be ticked; needs at least one name
- Series dialog: every name field prefilled from the entry's names, as the franchise dialog; the server fills the same names (R1)
- Cancel on the franchise: nothing created, entry not saved
- Cancel or failure after the franchise was created: franchise kept, form points at it, entry not saved; saving again asks only about the series
- Series tab (Add, Modify), franchise typed: franchise dialog prefilled from the series' names, no type pre-ticked; at least one type must be ticked

### Duplicate warning (media entries, groups, studio, publisher, person)

- Every entry type, and collection, franchise, series, on Add and Modify (R2)
- Studio, publisher, person Add: a name already known → refused, linking to the existing record (no Proceed Anyway)
- Every name of the record (EN, CN, each Alt piece) against every name of the other entries of its type; ignoring case, spaces, punctuation
- Nothing else compared (franchise, season…): the full duplicate key stays with Find Duplicates (D2)
- Match → "Potential Duplicate" popup listing the matching entries with franchise and season; Proceed Anyway or Cancel; nothing refused

### Per media type

| Type | Required on Add and Modify | Built-in defaults | External search |
|---|---|---|---|
| Anime | Name; franchise | Not Yet Aired; Might Watch; 本傳; Original | MAL + prefill |
| Anime Movie | Name; franchise | Not Released; Cinema; Might Watch | MAL + prefill |
| Movie | Name; franchise | Not Released; Might Watch; Reality; 本傳 | TMDB → IMDb |
| TV Show | Name; franchise | Season 1; TV; 歐美劇; Not Yet Aired; Might Watch | TMDB → IMDb |
| Cartoon | Name; franchise | TV; Not Yet Aired; Might Watch; 本傳 | TMDB → IMDb |
| Manga | Name; franchise | Might Read; 本傳 | MAL + prefill |
| Book | Name; franchise | Might Read; 本傳 | MAL + prefill; Open Library |
| Comic | Name; franchise | Might Read | Comic Vine |
| Game | Name; franchise | Main; Might Play | IGDB |
| H-Comic | Region; name; franchise | Might Read; region swaps untouched restricted sources | MAL (Hentai genre) + prefill |
| H-Game | Name; franchise | Main; Might Play | IGDB |
| Hentai | Name; franchise | Not Yet Aired; Might Watch | MAL (Rx) + prefill |

- Name: at least one of EN, CN, Roman, JP, Alt, every type (R5)
- Modify sends the whole record (PUT), every type (D5)

- Toasts: one wording for every type, the type named: Add "\<Type\> added successfully."; Save "\<Type\> updated successfully."; Save & Replace "\<Type\> updated and enriched successfully."
- A successful save scrolls the page back to the top, where its toast shows: Add and Modify, every media entry, group and entity (person, character, studio, publisher)
- Anime Modify: season and part read back from the stored "Season N Part M"; broadcast time as HH:MM
- H-Comic: each region shows its own name field only (JP or KR)
- H-Comic: Modify shows animation status read-only, left out of the save, while a hentai adapts it
- Any count below 0, or progress above a known total, refused by the form and the server, every type (R7)

### Per record: groups, entities, options, aliases, quotes, memes, Fav 3x3

| Record | Required on Add | On Modify | Saved with the record (one request, D5) |
|---|---|---|---|
| Collection | One name | PUT: names, cover franchise; "Save Changes" | Rating; 待補充 (Add); labels last, cascading |
| Franchise | One name | PUT: names, types, collection, main and per-type 3x3 covers (cover and plan pickers offer media entries of all 12 types; gated ones only to a session that can see the type), size-group override; retype into another family than an entry it holds refused [rule → R1]; collection typed, not picked → new collection dialog, as the franchise dialog | Rating and expectation; 待補充 (Add); labels last; related franchises. Plan Next, Rewatch save on their own |
| Series | One name; franchise picked | PUT; franchise picked or typed (as the pickers above); main cover, size-group override | Rating and expectation; labels last; related series. Plan Next, Rewatch save on their own |
| Quote / Meme | Entry (owner); text or image | Edited inline (PATCH), deleted (Deleting other records, below) | — |
| Studio | One name | PUT; all listed up front, searched on four names | Rating; logo; related companies |
| Publisher | One name | PUT; scope set sent whole | Rating; logo; related companies |
| Person | One name | PUT with every role, scope, affiliation (hidden ones kept); fills from MAL / TMDB when a fill column is blank | Rating; photo |
| Character | One name | PUT; fills from MAL when a fill column is blank; "Sync from cast" only with no unsaved changes | Rating; photo |
| Identity | Character picked; one name | PUT; character read-only | Photo; rating |
| Option | Category; one value | PUT value, scopes, usages, aliases (whole list); sort order, remark unchanged | Count appended / failed; form cleared only when none failed |
| Alias | — | Same | Case or space variants of one source refused [rule → R8] |
| Fav 3x3 | — | Drag into slots; each changed entry's slot map patched (stamps it modified) | — |

### Related records (studio, publisher, franchise, series)

- Modify: changes held on the page, written only by the record's Save, in its one request; leaving without saving drops them
- A save sends one record's whole related list
- "Also related to" ticks: each row of the list has one for every other row, to relate those two records to each other too; one tick per pair, shown the same on both rows; sent once per pair

## Delete page

### Media entries

- Only from the Delete page, any of the 12 types; confirm dialog; an entry the viewer cannot see → "not found"

- Afterwards, every type: offers to delete its series when it was the series' last media entry; offers to delete its franchise when it was the franchise's last media entry
- A failed follow-up delete reported, as group delete

### Collection, franchise, series

- Confirm dialog lists every member with a count per type; Confirm disabled until the list has loaded
- Franchise, series: Cascade Delete tickbox; ticked → one request: every listed entry (as in Deleting an entry; R4), then the franchise's series, then the group; any failure → nothing deleted
- Franchise, Cascade Delete unticked → dialog says how many entries and series will be left with no franchise, and that they show in "Entries and series without a franchise" (D2)
- Deleting a series also offers to delete its franchise when it is the franchise's only series and every entry of the franchise is in a series; a failure is reported

### Other records: confirmation

| Record | Confirm |
|---|---|
| Character | Casting count; refused if it changed |
| Identity | Casting count |
| Person | Credit count |
| Studio | Credit count |
| Publisher | Credit count |
| Quote | Inline |
| Meme | Inline |
| Option | Dialog |
| Image | Dialog |
| Resource group | Dialog |
