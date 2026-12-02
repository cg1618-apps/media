# Changes to make

## Code

- [ ] **Unused code still in the app**: unused airing-type order, H-Comic franchise check, entry-franchise lookup (docs already list two as dead) — rec: delete, with their doc rows
- [ ] **Entry needs at least one name on the server** (R5): refuse an entry with every name blank on Add, Modify and any direct save, as people / companies already are; Pull reports and skips such a row; drop the "(unnamed …)" search-name fallback and the "Unknown Title" display once no such entry can exist (check existing data first)
- [ ] **Check "Entries and series without a franchise"** (R1, P3): Control Center check listing entries and series with no franchise, linking to Modify; counts in Calculate All's report; franchise delete with Cascade Delete unticked says how many entries and series it leaves without one (P1)
- [ ] **Series within the entry's franchise, created when new** (R1): entry's franchise resolved first; series picked from another franchise refused (422); typed series name matched within the entry's franchise only (EN, CN, Alt pieces, ignoring case); no match → series created under that franchise, typed text as its name — every type with a series, on Add, Modify and Pull (Pull no longer skips the row); blank → no series
- [ ] **Series must have a franchise** (R1): Add, Modify (Series tab) and direct saves refuse a series with no franchise (422); Modify's Series tab requires it; the server fallback (franchise found by the series' own names in either family, else a new Anime-typed franchise) removed; Pull: a Series row whose franchise cell is blank or not found keeps the series without a franchise, creates none, and it shows in the check above
- [ ] **Pull: one name-lookup rule, nothing silent** (R1): Anime's franchise cell works as the other 11 types (unknown name → franchise created, row no longer skipped); a name matching two or more franchises / series / collections → link left empty and reported, never the first match; every created franchise or series, empty link and ambiguous name reported in the Pull result with counts and names (collection left empty included)
- [ ] **Franchise type: only the 11 types, at least one** (R1): refuse any type outside Anime, Movie, TV, Cartoon, Manga, Book, Comic, Game, H-Comic, H-Game, Hentai on every path (Pull: row skipped, reported); Add, Modify and direct saves refuse a franchise with no type; Pull may leave one untyped (blank type cell)
- [ ] **Check "Franchises without a type"** (R1, P3): Control Center check listing untyped franchises, linking to Modify; count in Calculate All's report
- [ ] **Series tab's new-franchise dialog: no type pre-ticked** (P1): today Anime is pre-ticked; at least one type must be ticked before it saves
- [ ] **Check "Empty franchises and series"** (R1, P3): Control Center check listing every franchise and series with no entries, linking to Modify; nothing deleted automatically; counts in Calculate All's report
- [ ] **Series name unique within its franchise** (R2): refuse a series sharing any name (ignoring case; each Alt piece) with another series in its franchise, on Add, Modify, direct saves (422); Pull skips and reports the row; check existing data first
- [ ] **Option value unique per category ignoring case and spaces** (R2): constraint on category + lower(trim(value)), as `uq_system_option_alias_normalised`; replaces `uq_system_option_value`; check existing data first
- [ ] **Drop the person, studio, publisher name constraints** (R2): `uq_person_name`, `uq_studio_name`, `uq_publisher_name` (four names together) removed; Find Duplicates and Merge remain
- [ ] **Drop the game copy constraint** (R2): `uq_game_copy_row` removed; one person may hold several copies of a game on one storefront and format; Pull matches a Game Copy row by its id only (the user + game + storefront + format fallback in `app/services/pipelines/pull.py` removed)
- [ ] **Merge for entries, collections, franchises, series** (R2, R11): fixes their duplicates as people's are; what moves per R11 once decided
- [ ] **Duplicate key: more fields must be equal** (R2, `app/services/domain/duplicates.py`): Anime Movie + release type; Movie + main flag (`is_main`), movie type; TV Show + airing type, region; Cartoon + airing type; Manga + region; Book + region, type, version
- [ ] **Duplicate warning: every type, Add and Modify** (R2): today Add only, Anime / Anime Movie / Movie / TV Show, one name; becomes every name of the record (EN, CN, each Alt piece) against every name of other entries of its type, ignoring case, spaces, punctuation; popup lists the matches with franchise and season; Proceed Anyway or Cancel
- [ ] **Find Duplicates: more records** (R2, P3): entries and series with no franchise compared (a blank franchise / series counts as equal); collections by any name; characters by any name + a franchise in common through their casts
- [ ] **Data completeness tier per entry** (R3): computed from the type's field table (Complete, Sufficient, Temporarily complete — Manga, Book, Comic while the Serialization Status is on-going —, Minimum, Incomplete); never set by hand; meeting both Temporarily complete and Sufficient shows Temporarily complete
- [ ] **Does not exist mark** (R3): per-field mark on an entry, counted as filled; mark button beside each field of the type's table in the edit form (hidden behind a toggle if too busy); edit form shows the tier on Save; Control Center list of entries short of a tier with their missing fields and the same buttons; one field-marks value per entry, carried by Backup / Pull as one column per type tab; typing or Fill writing a value clears it
- [ ] **Fill picks entries below Complete** (R3, P3): missing-values test = the type's Complete fields, a Does not exist field counting as filled
- [ ] **Cover file kept while used** (R4): every path that deletes a cover file (entry, publisher, studio delete; Remove Uncast; Clean Orphans; image delete) first checks nothing else names it (another record's cover column, an image attachment, a cast photo); used → file kept
- [ ] **Data History records only groups, media entries and entities** (R4): `deleted_record` rows written for collection, franchise, series, media entry, person, character, character identity, studio, publisher deletes (merge loser, Remove Uncast, Clean Orphans included); no longer for order, note, meme, quote, plan-next row, option, resource, relation, canvas Reset, game choice block and link (`order.py`, `note.py`, `meme.py`, `quote.py`, `plan_next.py`, `options.py`, `resources.py`, `media_relation.py`, `game_choice.py`)
- [ ] **Media entry delete removes its cast rows and image attachments** (R4): cast rows and voices deleted with the media entry; attachments deleted, and the image (row and file, uploaded or downloaded) too when nothing else uses it
- [ ] **Studio delete removes its logo file** (R4), kept while anything else uses it
- [ ] **Cover download never overwrites a shared file** (R4, R10): when another record uses the current `covers/<type>/<id>.jpg`, the download writes a new file and repoints only this record

## Docs

- [ ] catalogue.md ← R1, R2, R4
- [ ] data-completeness.md (new) ← R3
- [ ] entry-types.md ← R5, R6, R7
- [ ] options.md ← R8
- [ ] systems/labels.md (new) ← R9
- [ ] systems/images.md (new) ← R10
- [ ] systems/credits-and-tags.md, systems/people-and-characters.md (new) ← R11
- [ ] systems/tracking.md (new) ← R12, R13
- [ ] systems/game-copies.md (new) ← R14
- [ ] systems/relations.md ← R15
- [ ] systems/orders.md, systems/plan-next.md ← R16
- [ ] systems/notes.md, systems/quotes-memes.md, systems/requests.md ← R17
- [ ] systems/derived-data.md (new) ← R18
- [ ] frontend/pages.md ← P0, P4
- [ ] frontend/admin-pages.md ← P1, P2
- [ ] data-actions.md ← P3
- [ ] authentication.md, authorization.md, account.md, viewers.md ← Access
- [ ] business-rules.md: deleted once split
- [ ] docs/README.md index updated
- [ ] **Repository docs out of date**: Replace table omits the AniList fetch for Anime, Anime Movie, Manga; the credits-and-tags doc names a credit-deletion helper that does not exist; the business-rules doc names a game-completion helper that does not exist; code comments count "nine" or "eight" media types (12) — rec: fix in the docs pass of this review
