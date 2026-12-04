# P1. Add, Modify, Delete

## Add page: which records it adds, and its buttons

- Entries tab: the 12 types; H-Comic, H-Game, Hentai only to a session that can see that type
- Structure tab: Collection, Franchise, Series, Quote, Meme
- Entity tab: Studio, Publisher, Person, Character, Identity
- System tab: System Option (Options, Tags, Common Options), Alias
- Save button "Append Entry" ("Saving..." while running); Identity has "Add Identity", Alias "Save Aliases"; Studio, Publisher, Person, Character grey until a name is typed
- Every form starts from the defaults set on the /defaults page, else the built-in defaults; reset to them after each append [FB]

## Add page: flags, 待補充 mark and content labels

- Entry flags (Pin, Plan Next, Redo): on the 12 entry tabs; sent with the create request
- 待補充 (Needs Work) mark: on the 12 entry tabs + Collection, Franchise, Series; saved after the create request; failure → "Saved, but its 待補充 mark failed to save"
- Content labels: on the 12 entry tabs + Collection, Franchise, Series, Person; a gated type's own label pre-ticked and locked; on Franchise, a gated franchise type's label required
- Label tag field and content-label picker mirror each other on the 9 non-gated types

## Add page: filling the form from an existing entry or an external search

- Search existing entry (every entry tab): same type only; fill-only, like the MAL prefill
    - A field ticked for the type on /defaults ("Fill … when choosing an existing entry") takes the picked media entry's value only while the form's field is blank, an empty list, or still at the type's starting default
    - A blank picked value clears nothing
    - Franchise / series / collection picker: id and name filled together, only when both are blank
    - Toast says whether anything was filled
- Result picked from an external search (MAL, TMDB, Open Library, Comic Vine, IGDB)
    - id and link written only where blank; a form already linked to another record of that source → nothing written, "Already linked to … - clear it first"
    - Title written into one name field, only when blank
    - MAL (Anime, Anime Movie, Manga, Book): then MAL's data fetched and written into every field blank or still at its default (prefill); a late answer for an earlier pick is dropped; a failed prefill keeps id and link, warns
    - TMDB (Movie, TV Show, Cartoon): resolved to the IMDb id first; no IMDb id → nothing written, "enter the IMDb link by hand"
    - Open Library (Book), Comic Vine (Comic), IGDB (Game, H-Game): id, link, EN name; IGDB also CN / JP names, only where blank
- Restricted-source rows a new entry starts with, per type (editable on /defaults): Anime, Anime Movie Gimy, Anime1; Movie, TV Show, Cartoon Gimy; Manga 漫畫櫃 (電腦版), 漫畫櫃 (手機版), 漫畫人; Comic BatCave; Book, Game none; H-Comic 禁漫天堂 (JP) or 禁漫天堂 + six KR sources (KR); H-Game none; Hentai Hanime1

## Franchise required, and which franchises the picker lists

| Media type | Franchise required on Add | Picker lists franchises typed |
|---|---|---|
| Anime | Yes | Anime, untyped |
| Anime Movie | Yes | Anime Movie, untyped |
| Movie | No | Movie, untyped |
| TV Show | No | TV, untyped |
| Cartoon | Yes | Cartoon, untyped |
| Manga | Yes | Manga, untyped |
| Book | Yes | Book, Anime, Manga, untyped |
| Comic | Yes | Comic, untyped |
| Game | Yes | Game, untyped |
| H-Comic | Yes | Any restricted type |
| H-Game | Yes | Any restricted type |
| Hentai | Yes | Any restricted type |

- Modify: franchise optional for every type
- Franchise box left blank, nothing found → new franchise created [rule → R1]; the form asks first only when franchise text was typed; blank box → created without asking
- Which franchise / series the entry is saved into: R1

## Franchise and series pickers on Add / Modify

- Franchise picked → Series box lists only that franchise's series
- New franchise typed → no existing series offered; a new one can be typed
- Franchise blank → Series box lists the series of every franchise the picker lists; picking one fills in its franchise
- Re-picking or retyping the franchise clears the series
- Save refused when the franchise is new but the series is an existing one ("That series belongs to another franchise"); the server refuses it too (R1)
- Entry counts in the pickers: only entries the viewer can see
- Series tab, parent franchise: required; on Add picked from the list; on Modify picked or typed

## New franchise or series typed: confirm dialogs

- Dialog shown when the box holds text not picked from the list
- Both new: franchise dialog first, then series dialog; series created under the new franchise
- Franchise dialog: five name fields prefilled from the entry's names (not the typed text); the entry's media type ticked and locked; other types of the same family the viewer can see may be ticked; needs at least one name
- Series dialog: every name field prefilled from the entry's names, as the franchise dialog; the server fills the same names (decided; today EN, CN, Alt only, Roman and JP empty)
- Cancel on the franchise: nothing created, entry not saved
- Cancel or failure after the franchise was created: franchise kept, form points at it, entry not saved; saving again asks only about the series
- Modify's Series tab, franchise typed: franchise dialog with EN = the typed text, no type pre-ticked; at least one type must be ticked

## Duplicate warning on Add and Modify

- Every entry type, on Add and Modify (R2)
- Every name of the record (EN, CN, each Alt piece) against every name of the other entries of its type; ignoring case, spaces, punctuation
- Nothing else compared (franchise, season…): the full duplicate key stays with Find Duplicates (P3)
- Match → "Potential Duplicate" popup listing the matching entries with franchise and season; Proceed Anyway or Cancel; nothing refused

## Add: pressing Append Entry (entry types)

1. Cast check (types with a cast): a cast row with no identity picked → refused
2. Exclusive-source check (Anime, Anime Movie): platform must be a Main Source marked Available
3. Type's required fields checked (per-type table below)
4. Duplicate warning (above); Cancel stops the save
5. Franchise / series creation dialogs when the typed name is new (above); Cancel stops the save
6. New credit and tag values added to their vocabularies (before the create on Book, Comic, Game, H-Comic, H-Game, Hentai; after it on the rest)
7. Create request (server steps below)
8. Cover chosen before saving → attached to the new entry
9. Credits and tags written; then the content labels
10. Cast written (types with a cast)
11. Autofill (the single-entry Replace) run, entry re-read; not logged in Data History
12. Toast: green success; yellow with the source's reason when a source failed or warned; yellow "Saved, but autofill failed: … - run Autofill later." when the route or the re-read failed
13. Form reset; "Added: \<name\>" banner with the entry's notes panel; 待補充 mark saved

## Add: what the server does on create

1. Split off from the entry's own columns: entry flags, nested lists (sources, exclusive source, book units, game copies, h-comic animation status) and the personal half (status, rating, progress: the acting user's list row)
2. Entry built; franchise and series resolved (R1)
3. Nested lists written; the type's derived fields computed; the type's save-time checks run
4. Commit; entry flags saved for the acting user

## Modify: opening a record

- Tabs: Entries (12), Structure (collection, franchise, series), Entity (studio, publisher, person, character, identity), System (system option, alias); Quote, Meme, Fav 3x3; gated tabs only to a session that can see the type
- Title search: any name field, accents and case ignored, first 10 hits; Anime / Anime Movie hits show the franchise's CN name or "Standalone"; series hits their franchise
- "Recently Modified": the 12 most recently updated records
- Deep link ?id=…&type=… opens the editor; no type → looked for across the entry lists; entity links open on their own tab
- Opening an entry
    1. Form filled from the stored row; blank status → the type's default
    2. Credits and tags fetched and merged; fetch failed → warning, those fields left out of the save, not wiped [FB]
    3. Cast fetched (types with a cast), ordered by role then position
    4. Content labels loaded
- Form body = the type's Add form, plus Structured Notes (saved on their own); page title = the record's name
- Marks section: flags (saved with the form); 待補充 (saved on toggle, not by Save); content labels (saved by Save, last)

## Modify: ribbon of other entries in the same franchise

- "Other entries in this franchise": the other entries of the franchise currently picked in the form, grouped by series; clicking one opens it; changes at once when another franchise is picked
- Badge on each entry: airing type (Anime), game type (Game, H-Game), region (H-Comic)
- Movie: no ribbon for the catch-all film franchises (獨立電影, 影集, Disney, Marvel), matched on CN, EN or Alt name
- No ribbon on the collection, franchise, series editors

## Modify: pressing Save / Save & Replace (entry types)

- Every entry type has both buttons; Save & Replace is the form's default submit (Enter in a field runs Save & Replace)

1. Cast check; exclusive-source check (as Add)
2. Content labels added → confirm "Adding the content label … hides this entry from every access mode that does not carry it … Save anyway?"; Cancel stops
3. Franchise / series creation dialogs when the typed name is new (above); Cancel stops the save
4. Book, Comic, Game, H-Comic, H-Game, Hentai: new credit / tag values added to their vocabularies first; Game refuses a developer or publisher not already known
5. Entry sent: whole record (PUT) or partial update (PATCH), by type (table below)
6. Other types: new credit / tag values added to their vocabularies, after the entry is sent
7. Credits and tags written (failure reported; entry stays saved)
8. Cast written (types with a cast)
9. Save & Replace only: Autofill run, entry re-read
10. Tab list updated, form reloaded from the saved (or re-read) row and its credits
11. Toast: Save → "Update successful." (Movie, TV Show: "… updated successfully."); Save & Replace → "Update and enrichment successful.", or the yellow warnings as Add
12. Content labels written last; entry now hidden in the current mode → "Saved. Its content labels hide it in your current mode" and the editor closes; Label tags re-read

## Modify: what the server does on save

1. Request split into flags, nested lists, personal half (list row) and the entry's own columns
2. The entry's own columns written; nested lists replaced whole (rows hidden from the editor kept)
3. The type's derived fields computed; the type's save-time checks run
4. Plan-next flags set or cleared for the acting user
5. Last-modified time (updated_at) stamped; save

|  | PUT: whole record sent | PATCH: partial update |
|---|---|---|
| Types | Movie, TV Show, Game | Anime, Anime Movie, Cartoon, Manga, Book, Comic, H-Comic, H-Game, Hentai |
| Request checked against the type's schema | Yes | No; unknown keys ignored, server-owned columns refused |
| Franchise / series | Always re-resolved | Only when the body names them |
| Cover focal point | Not written | Written |

## Which Add / Modify actions run Autofill

- Add save (all 12 types): Autofill runs after the entry, cover, credits, labels and cast are saved
- Modify: Save & Replace runs Autofill after the save; Save does not
- Add / Modify on an error: yellow "Saved, but autofill failed: … - run Autofill later."

## Add and Modify per entry type

| Type | Required on Add | Built-in defaults | External search | Modify sends (PUT whole / PATCH partial) | Extra server steps |
|---|---|---|---|---|---|
| Anime | EN, CN or Romaji; franchise; EP Finished ≤ EP Total | Not Yet Aired; Might Watch; 本傳; Original | MAL + prefill | PATCH | Exclusive-source check; Add: local derivations, previous-episode counts, seasonal buckets, music-status notes [rule → R18] |
| Anime Movie | EN, CN or Romaji; franchise | Not Released; Cinema; Might Watch | MAL + prefill | PATCH | Exclusive-source check; ONA keeps JP and TW dates equal [rule → R6] |
| Movie | EN, CN or Alt | Not Released; Might Watch; Reality; 本傳 | TMDB → IMDb | PUT | — |
| TV Show | EN, CN or Alt | Season 1; TV; 歐美劇; Not Yet Aired; Might Watch | TMDB → IMDb | PUT | — |
| Cartoon | CN or EN; franchise | TV; Not Yet Aired; Might Watch; 本傳 | TMDB → IMDb | PATCH | — |
| Manga | CN or EN; franchise | Might Read; 本傳 | MAL + prefill | PATCH | — |
| Book | CN or EN; franchise | Might Read; 本傳 | MAL + prefill; Open Library | PATCH | Units written, progress derived [rule → R12] |
| Comic | EN or CN; franchise | Might Read | Comic Vine | PATCH | — |
| Game | CN or EN; franchise; developer, publisher already known | Main; Might Play | IGDB | PUT | Copies written [rule → R14] |
| H-Comic | Region; CN or EN; franchise | Might Read; region swaps untouched restricted sources | None | PATCH | Animation status; vocabularies checked; region's unused columns cleared; label kept [rule → R9, R8] |
| H-Game | CN or EN; franchise | Main; Might Play | IGDB | PATCH | Copies; vocabularies checked; label kept [rule → R14, R8, R9] |
| Hentai | CN or EN; franchise | Not Yet Aired; Might Watch | None | PATCH | Vocabularies checked; label kept [rule → R8, R9] |

- Add's toast: "Entry appended and enriched successfully." (Anime), "Anime movie appended and enriched successfully.", else "\<Type\> appended successfully."
- Anime Modify: season and part read back from the stored "Season N Part M"; broadcast time as HH:MM
- H-Comic: each region shows its own name field only (JP or KR)
- H-Comic: Modify shows animation status read-only, left out of the save, while a hentai adapts it
- Forms' minimum of 0: browser hint only, server does not enforce it [rule → R7]

## Add and Modify for records that are not entries

| Record | Required on Add | On Modify | Saved after the record itself |
|---|---|---|---|
| Collection | One name | PATCH names, cover franchise; "Save Changes" | Rating; 待補充 (Add); labels last, cascading |
| Franchise | One name | PATCH names, types, collection, main and per-type 3x3 covers, size-group override; retype into another family than an entry it holds refused [rule → R1] | Rating and expectation; 待補充 (Add); labels last. Plan Next, Rewatch, Related franchises save on their own |
| Series | One name; franchise picked | PATCH; franchise picked or typed (as the pickers above); main cover, size-group override; updated_at not stamped | Rating and expectation; labels last. Plan Next, Rewatch, Related series save on their own |
| Quote / Meme | Entry (owner); text or image | Edited inline (PATCH), deleted (Deleting other records, below) | — |
| Studio | One name | PUT; all listed up front, searched on four names | Rating; logo |
| Publisher | One name | PUT; scope set sent whole | Rating; logo |
| Person | One name | PUT with every role, scope, affiliation (hidden ones kept); fills from MAL / TMDB when a fill column is blank | Rating; photo; labels last |
| Character | One name | PUT; fills from MAL when a fill column is blank; "Sync from cast" only with no unsaved changes | Rating; photo |
| Identity | Character picked; one name | PUT; character read-only | Photo; rating |
| Option | Category; one value | PUT value, scopes, usages, aliases (whole list); sort order, remark unchanged | Count appended / failed; form cleared only when none failed |
| Alias | — | Same | Case or space variants of one source refused [rule → R8] |
| Fav 3x3 | — | Drag into slots; each changed entry's slot map patched (stamps it modified) | — |

## Related companies, franchises and series on their forms

- A save sends one record's whole related list
- "Also related to" ticks: each row of the list has one for every other row, to relate those two records to each other too; one tick per pair, shown the same on both rows; sent once per pair

## Deleting an entry

- Only from the Delete page, any of the 12 types; confirm dialog; an entry the viewer cannot see → "not found"

| Type | Afterwards offers to delete its series when | Afterwards offers to delete its franchise when |
|---|---|---|
| Anime | Last entry of its series | Last entry, no series in the franchise |
| Manga, Book, Comic, H-Comic, H-Game, Hentai | Last entry of its series | As Anime, or when the series offer is ticked |
| Anime Movie, Movie, TV Show, Cartoon | Never | Last entry, no series in the franchise |
| Game | Never shown | Never shown |

## Deleting a collection, franchise or series

- Confirm dialog lists every member with a count per type; Confirm disabled until the list has loaded
- Franchise, series: Cascade Delete tickbox; ticked → each listed entry deleted in turn (as in Deleting an entry; R4), then the franchise's series; stops at the first failure, deletes already done stay
- Franchise, Cascade Delete unticked → dialog says how many entries and series will be left with no franchise, and that they show in "Entries and series without a franchise" (P3)
- Deleting a series also offers to delete its franchise when it is the franchise's only series and every entry of the franchise is in a series; a failure is reported

## Deleting other records: confirmation

| Record | Confirm |
|---|---|
| Character | Casting count; refused if it changed |
| Identity | Casting count |
| Person | Credit count |
| Studio | None |
| Publisher | None |
| Quote | Inline |
| Meme | Inline |
| Option | Dialog |
| Image | Dialog |
| Resource group | Dialog |

## Found while checking

1. **Typed name equal to an existing franchise or series, not picked**: creates a duplicate — rec: exact match (ignoring case, same family) used as if picked; dialog only when nothing matches
2. **Franchise dialog ignores the typed text**: names come from the entry — rec: typed text in EN (Latin) or CN (CJK), the rest from the entry
3. **Blank franchise silently matched or created** (Movie / TV Show on Add, every type on Modify) — rec: keep matching by name; ask through the franchise dialog before creating one
4. **Anime Movie: new franchise typed Anime, picker offers Anime Movie-typed** — a franchise created here is not offered next time — rec: picker also offers Anime-typed
5. **No duplicate warning for franchise, series, collection** (entries decided: quick name check, above) — rec: the same quick name check on their Add and Modify; a series sharing a name in its franchise is already refused (R2)
6. **Add writes content labels before the cast and Autofill**: a label the current mode lacks hides the new entry → the cast save answers not found and is lost; Autofill runs but its re-read fails, shown as "autofill failed"; no confirm on Add — rec: labels last, with Modify's confirm, as Modify does
7. **Vocabulary values created in two orders**: before the create on 6 types, after on 6 → a refused create leaves new values behind on the first 6 — rec: after the entry saves, on every type
8. **Modify checks nothing Add requires**: an entry saves with every name blank; Anime EP Finished above EP Total accepted — rec: the same required checks on both pages, and on the server
9. **Partial-update (PATCH) saves not checked against the schema** (9 of 12 types): Anime's release-date format, Original / Remake vocabulary, special-episode normalisation and the like skipped on Modify; only H-Comic, H-Game, Hentai re-check vocabularies — rec: check PATCH against the type's update schema (partial), then one method for all 12 (decided in A: Movie, TV Show, Game move to PATCH, which loses their checks without this)
10. **Series edit does not stamp updated_at** → never rises in "Recently Modified" — rec: stamp, as collection and franchise
11. **Franchise Modify cover and plan pickers cover 8 types**: Game, H-Comic, H-Game, Hentai entries cannot be a cover or count as held — rec: all 12; restricted ones only to a session that can see them
12. **Person and Character Modify Save fetches** MAL / TMDB whenever a fill column is blank, unlike entries — rec: Save fetches nothing, Save & Replace fetches (decided in A)
13. **Add on an existing studio, publisher or person name**: "appended" toast; rating, logo / photo written onto the existing record; a person's labels replaced — rec: say it already exists and ask before writing onto it; never replace labels from Add
14. **Character has no content-label picker**, unlike Person — rec: add it, as Person (touches R9)
15. **Franchise Add: collection typed, not picked** → saved with no collection, silently — rec: refuse, or offer to create, as the franchise dialog
16. **Offers to delete the emptied series / franchise differ by type**; Game shows none — rec: one rule for all 12: series offered when last entry of it; franchise when last entry of it
17. **Deleting the emptied series / franchise after an entry delete: failure not reported** (group delete reports it) — rec: report, as group delete
18. **Studio, publisher delete: no count confirmation** — rec: credit count, as person

Corrected from the inventory: Add requires a franchise on 10 types, not 2; franchise + series creation is two dialogs (#573); Add and Save & Replace call Autofill after the save; Add calls Autofill after cover, credits and cast on every type (#576); every entry type has Save / Save & Replace on Modify, and PUT has no replace switch; external picks write id and link only where blank and warn on another record's link; Comic is filled from Comic Vine on append; a blank form credit no longer erases a fetched one; Movie's vocabulary-after-replace gap gone; Add saves content labels with the credits, before cast and Autofill (not last); Person has content labels on Add and Modify (#566)
