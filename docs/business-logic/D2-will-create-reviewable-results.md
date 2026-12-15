# D2. Will create reviewable results

- Each run and check is a button in the Control Center's Calculate & Fix block; pressed → its results in a pop-up (P3)

## Runs

### Remove Uncast Characters (on no cast)

1. Lists every character on no entry's cast: name, identity count, whether it has a portrait; all ticked; none → "Every character is cast on something."
2. Remove Selected: each re-checked; cast on something since, or already gone → skipped
3. Detach every image of the characters and their identities; delete downloaded files nobody else uses [rule → R10]
4. Delete the characters; identities go with them [rule → R4]
5. Toast "Removed N uncast characters." (+ "Skipped M no longer uncast or already gone."); log entry with the count

### Seasonal Rows No Anime Holds

1. Lists every seasonal row (R6) whose season no anime holds, with all four counts 0 and no rating: season, person; newest season first, then by username; all ticked; none → "Every seasonal row's season is held by an anime, or has counts or a rating."
2. Remove Selected: each re-checked; an anime holds the season since, a count above 0, a rating, or already gone → skipped
3. Delete the rows
4. Toast "Removed N seasonal rows." (+ "Skipped M no longer unheld and empty, or already gone."); log entry "Remove Seasonal Rows No Anime Holds" with the count

### Check & Download Covers

- Check button
    1. Every stored file compared with what the database references: entry covers, person photos, characters, identities, publishers, studios; a casting's own photo counts as referenced
    2. File whose record exists but does not point at it → "not linked"
    3. File no record owns → "orphaned"
    4. Entry of any of the 12 types with a cover recorded but no file → "missing"
    5. Opens "Cover Image Check" with the three lists and "Checked N entries with a cover image record."
- Set All Cover Image Fields: every media entry, person, character, identity, publisher and studio with an empty image field whose image file exists → field set to that file; toast "Set N cover image fields."
- Delete All Orphaned Files: re-check, then delete every file no record owns; toast "Deleted N orphaned images."
- Download Selected / Download All
    1. Skip an entry whose file has appeared since the check
    2. Skip an uploaded cover (cannot be fetched again); counted
    3. Skip an entry with no source (table below); counted
    4. Clear the cover field and re-run the type's fill (D4), which also fills any other blank field
    5. Save each media entry as it is done; one that fails → reported by name, skipped, the run goes on
    6. Toast "Downloaded X of Y missing cover images." + the two skip counts + the failed media entries
- Check, Set All, Delete All Orphaned and Download each write a log row

| Type | Fetched from | Skipped when |
|---|---|---|
| Anime | Tenrai | no MAL id; or airing type set and outside TV, Movie, ONA, OVA, Special |
| Anime Movie | Tenrai | no MAL id |
| Movie, TV Show, Cartoon | TMDB / OMDb | no IMDb id |
| Manga | Tenrai | no MAL id |
| Book | Tenrai; no MAL link → Open Library | neither a MAL link nor an Open Library id |
| Comic | Comic Vine | no Comic Vine id |
| Game | IGDB, then Steam | no IGDB id or Steam appid |
| H-Comic | Tenrai | no MAL id |
| Hentai | Tenrai | no MAL id |
| H-Game | DLsite, Steam, IGDB | none of the three |

### Music To Track

- Anime whose song list or song carries the viewer's own music status Need, Pending or No Full Version; empty without the music-status feature
- Read-only, not logged

### Single-Entry Groups

- Not logged
- Lists:
    - Franchises holding exactly one media entry, that media entry a Movie or Anime Movie
    - Series holding exactly one media entry, any type
    - Collections holding exactly one franchise
- "Reviewed - keep": records the current lone member (media entry; for a collection, franchise); the group stays hidden until that member is replaced
    - Refused when the group no longer holds exactly one member, or is gone

### Data Completeness

- Every media entry of the 12 types, grouped by its tier (R3): Complete, Sufficient, Temporarily complete, Minimum, Incomplete; gated rows hidden from a viewer who cannot see them
- Each row: media entry (links to its Modify page), type, the fields it still needs for each tier above its own, each with the Does not exist mark button (R3); a Complete row needs none
- Pop-up: one collapsible section per tier with its count, Complete collapsed; 50 rows per page in each section; filter by type
- A mark set → the row's tier recomputed in place
- Not logged

### Media entries without a known total

- Media entries of the types with a progress counter (R12) with none of their totals known; one known total is enough to leave it out (a Manga with a volume total and no chapter total → not listed)
    - Totals: Anime, TV Show, Cartoon, Hentai: episodes; Manga: volumes, chapters; Book: chapters, original volumes, TW volumes; Comic: issues; H-Comic: pages, chapters
- Grouped by release status: Finished (Finished Airing, 完結, 腰斬); Not finished (anything else, empty included)
- Each row: media entry (links to its Modify page), type, release status; nothing changed automatically
- Gated rows hidden from a viewer who cannot see them
- Read-only, not logged

### MAL names not matched

- Every studio (Anime, Anime Movie) or author / illustrator (Manga, Book) a MAL fetch named that matched no studio or person, or several by name (R11); held by the fetch, never created
- Grouped: None found; Several found (with the candidates)
- Each row: MAL's name, MAL id and link, the media entry (links to its Modify page), role
- Actions per row:
    - Link to an existing studio / person: it gets MAL's id and link, MAL's spelling added to its Alt name
    - Create: new studio / person named as R11, with MAL's id and link
    - Either way, the studio / person added to the media entry's role unless already credited there (beside what the role holds, nothing removed: MAL can name two studios and the fetch may have matched one); the row goes
- A later fetch that finds the studio / person (by MAL id or name) → row goes
- Held in a local table, not a sheet tab (not in Backup or Pull); the next Fill rebuilds it
- Gated rows hidden from a viewer who cannot see them
- Not logged

### Game price checks

- Read the installation owner's copies (D6), whoever presses the button; no installation owner → nothing listed, and the pop-up says so
- Free Games With a List Price
    1. Lists Games and H-Games with a Free copy whose list price is not 0 in every region (blank counts as not 0), with storefronts and prices; all ticked; none → "Every free game's list price is already 0."
    2. Set Selected to 0: each re-checked; no longer qualifying → skipped; else US, JP, TW list prices set to 0
    3. Toast with the count (+ skipped); log entry "Zero Free Games' List Price" with the count
- Bought Copies Without a List Price: lists each Bought copy whose game's list price is blank or 0 in every region, with a link; read-only, not logged
- H-Game rows left out by the server for a viewer who cannot see H-Game

### Not-Needed Note Sections With Rows

1. Lists each Game / H-Game section marked Not needed that holds rows (R17), counted over every row as Mark empty sections counts: media entry (links to its Modify page), type, section, rows; by name, then the section's place on the page; none → "Every note section marked not needed is empty."
2. Clear mark, per row: re-checked; no longer marked, no longer holding rows, or gone → skipped; else the mark cleared and the row goes
3. Toast "Cleared N Not needed mark(s)." (+ "Skipped M no longer marked or empty, or already gone."); log entry "Clear Not Needed Marks" with the count
- H-Game rows left out by the server for a viewer who cannot see H-Game

### Find Duplicates

- Read-only, not logged: two records flagged when they are duplicates by the key (R2); A = B and B = C → one group A, B, C; gated rows hidden from a viewer who cannot see them
- Also checks entries and series without a franchise, collections, characters (R2)
- An untyped franchise compared by name against every franchise (R2)

### Clean Orphans

- Local rows the Google Sheet no longer names (D6: Pull only adds and updates, so a delete on one machine reaches the other only through this)
- Scan
    1. Reads the sheet's Collection, Franchise, Series, Media and 12 entry tabs; an unreadable tab, or an empty tab whose local table holds rows, aborts the whole scan with a message, nothing listed; an empty tab whose local table is empty too → nothing to compare, the scan goes on
    2. Local entry offered for deletion when no sheet row matches its id, its type + public id, or its display name (an empty name never matches)
    3. Per candidate: everything deleting it removes, each counted (credits, tags, sources, labels, notes, memes, Needs Work, relations, order steps, plan rows, game copies, ratings, book units, every person's list rows, the cover file), and what it unlinks (quotes)
    4. Entry-type row (e.g. an anime row) with no shared Media row → reported as an anomaly, never offered
    5. Collection, franchise, series offered when no sheet row matches its id, public id, EN name or CN name; member count shown (members kept, unlinked) (R4)
    6. Last successful Backup's time shown
- Pop-up: nothing pre-ticked; "Select all older than the last Backup" skips rows created after it ("Created after the last Backup - probably yours, not garbage."); no Backup ever → selects nothing; none → "Nothing to clean. Every local row is still named in the sheet."
- Delete N selected
    1. Re-scan
    2. Delete media entries, then series, then franchises, then collections
    3. Skip a row no longer a candidate or already gone
    4. Each recorded under deleted records, then deleted; its cover file deleted from disk, as media entry Delete (R4)
    5. Saved together; logged "Clean Orphans" with counts per tab
    6. Pop-up scans again
- Scan abort logs nothing

## Checks

### Entries and series without a franchise

- Lists every entry (all 12 types) and every series with no franchise; gated rows hidden from a viewer who cannot see them
- Each row links to its Modify page; the fix is a Modify save, which requires a franchise (R1)
- Read-only, not logged

### Franchises without a type

- Lists every franchise with no type; gated rows hidden from a viewer who cannot see them
- Each row links to its Modify page; the fix is a Modify save, which requires a type (R1)
- Read-only, not logged

### Empty franchises and series

- Lists every franchise and series with no entries; gated rows hidden from a viewer who cannot see them
- Each row links to its Modify page; nothing deleted automatically
- Read-only, not logged

### Progress above total

- Lists every list row whose progress is above the total it displays (R7): person, media entry, count, total; gated rows hidden from a viewer who cannot see them
- Each row links to the media entry; nothing changed automatically
- Read-only, not logged

### Book totals and unit rows

- Lists every book with more arc rows than its arc total, or whose arcs' chapter counts add up to more than its chapter total (R7), or holding unit rows of a kind its book type does not take (R12: 輕小說 / 小說 volumes only; 網路小說 arcs): book, total, row count or chapter sum, or the kind; fewer rows than the total not listed; gated rows hidden from a viewer who cannot see them
- Each row links to the book; nothing changed automatically
- Read-only, not logged

### Values not on their list

- Lists every fixed-choice value not on its list (R8): media entry or record, field, value, the list it belongs to (fixed in code); tags left out; gated rows hidden from a viewer who cannot see them
- Each row links to the media entry or record; nothing changed automatically
- Read-only, not logged

### Companies on games without an IGDB link

- Lists every studio and publisher with no IGDB id credited on a Game or H-Game that has one (R11): company, its media entries; gated rows hidden from a viewer who cannot see them
- Fill Game / H-Game links them; nothing changed automatically
- Read-only, not logged

### Relations breaking the pair rules

- Lists every stored relation against R15's rules: a pair related more than once (any kinds, either direction); a DLC with a media entry that is not Game / H-Game at either end; gated rows hidden from a viewer who cannot see them
- Each row links to both media entries; nothing changed automatically
- Read-only, not logged

### Order steps beyond their total

- Lists every order step whose episode / chapter / issue range ends beyond its media entry's known total (R16): order, media entry, range, total; gated rows hidden from a viewer who cannot see them
- Each row links to the order; nothing changed automatically
- Read-only, not logged

### Sequels not linked

- Lists, in franchises Seed Sequel Relations skips because they hold a relation, every neighbouring pair its rule finds (R15) with no relation between them: franchise, the two media entries in order; gated rows hidden from a viewer who cannot see them
- Each row links to both media entries; nothing changed automatically
- Read-only, not logged
