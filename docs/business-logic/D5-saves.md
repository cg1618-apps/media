# D5. Saves

## Every save

- A save fetches nothing, on every type (Add and Modify); Autofill (D4) is a separate step after it
- Every save (Add, Modify) of every media type reads ids from links and runs its type's post-processing (D1, D3)
- Every save of a media entry also rebuilds the built-in orders of its franchise, series, collection; Anime, Movie, TV Show, Cartoon, Comic: the size groups of its franchise and series (D1)
- Studio, publisher, person, character saves read their ids from links too
- Every save (media entry, entity, group) is one request and one commit, the record's rating, labels, cover / logo / photo and 待補充 mark included; any failure → nothing saved
- A refused save → 422 with a plain message; anything else → a plain 500, the detail only in the log
- Sources: Guides and Notes rows on Game and H-Game only; one on any other type → refused (422), nothing written; their names are stored as typed, no option created

## Media save (add)

1. Page checks and dialogs (P1): cast rows have an identity; exclusive source; required fields; duplicate warning; content-label confirm; new franchise / series dialogs
2. Create request: the whole form in one request (media entry, credits, tags, cover, cast, labels); on the server, one commit:
    1. Fixed-choice values checked (R8); required fields, at least one name (R4, P1); the franchise's family (R1)
    2. Split off from the media entry's own columns: entry flags, nested lists (sources, exclusive source, book units, game copies, H-Comic animation status), the personal half (the acting user's list row)
    3. Media entry built; franchise and series resolved (R1)
    4. Nested lists written
    5. The type's own derivations and checks (table below)
    6. Ids read from links (D1); post-processing (D3); built-in orders, size groups (D1)
    7. Anime: empty previous-episode counts filled for its franchise and series; missing seasonal rows; one empty music-status note per song list; a failure in these does not block the save
    8. Every type: new credit and tag values added to their vocabularies; a typed person or company not yet known created (R11)
    9. Cover chosen before saving attached
    10. Credits and tags written, tag scopes added (D1)
    11. Cast written (types with a cast)
    12. Acting user's list row and entry flags written
    13. Content labels written last
    14. Commit; any failure → nothing saved
3. Autofill (D4) run, media entry re-read; not logged in Data History

## Media save (modify)

1. Page checks and dialogs (P1): cast check; exclusive source; required fields; duplicate warning; content-label confirm; new franchise / series dialogs
2. Save request, whole record (PUT), in one request (media entry, credits, tags, cast, labels); on the server, one commit:
    1. Fixed-choice values checked, changed ones only (R8); required fields, at least one name (R4, P1); the franchise's family (R1)
    2. Request split into flags, nested lists, personal half (list row) and the media entry's own columns
    3. Own columns written; nested lists replaced whole (rows hidden from the editor kept)
    4. The type's own derivations and checks (table below)
    5. Plan-next flags set or cleared for the acting user
    6. Acting user's list row written; Anime: a status change recounts that person's seasonal counts
    7. Franchise and series resolved (R1)
    8. Ids read from links (D1); post-processing (D3); built-in orders, size groups (D1); Anime: empty previous-episode counts filled for its franchise and series, missing seasonal rows, a failure not blocking the save (D1)
    9. "Does not exist" marks cleared on fields now holding a value (R3)
    10. Every type: new credit and tag values added to their vocabularies; a typed person or company not yet known created (R11)
    11. Credits and tags written, tag scopes added (D1)
    12. Cast written (types with a cast)
    13. Content labels written last
    14. Last-modified time (updated_at) stamped; commit; any failure → nothing saved
3. Save & Replace only: Autofill (D4) run, media entry re-read

- Anime's previous-episode counts: filled only while empty (R7), on every anime save: Add, Modify (Save and Save & Replace), the Seasonal page's bulk edits
- PUT / PATCH: every media type takes both, a whole-record update (PUT) and a partial update (PATCH)
    - Modify's save: PUT, every media type
    - PUT: the whole request checked against the type's field list first; one bad field refuses the save
    - PATCH: each field sent checked (dates, fixed choices R8, counts R7, names R4); unknown keys ignored; server-owned columns refused; franchise and series only when sent
    - PATCH: partial edits only: the tracker, inline edits on detail pages, the Seasonal page's bulk edits
- Own derivations and checks each type's save includes:

| Type | Own derivations and checks |
|---|---|
| Anime | Exclusive-source check; after post-processing: missing seasonal rows and empty previous-episode counts (every save), music-status notes (Add) |
| Anime Movie | Exclusive-source check; ONA keeps JP and TW dates equal (R6) |
| Movie, TV Show, Cartoon, Manga, Comic | — |
| Book | Units written, progress derived (R12); volume-only types' arc and chapter totals cleared, reader's position folded (D1) |
| Game | Copies written (R14) |
| H-Comic | Animation status; vocabularies checked; region's unused columns cleared; label kept (R9, R8) |
| H-Game | Copies; vocabularies checked; label kept (R14, R8, R9) |
| Hentai | Vocabularies checked; label kept (R8, R9) |

## Entity save

Add:

1. Page checks (P1): required fields; studio, publisher, person: a name already known → refused, linking to the existing record
2. Save request (record, rating, labels, logo or photo, 待補充 mark); on the server, one commit:
    1. Studio, publisher, person: first name looked up (ignoring case and spacing); found → refused (422), naming the existing record
    2. Character: never matched by name; fixed-choice values checked (R8)
    3. Record created; character: appearance and trait written, new values added to their vocabularies
    4. Ids read from links (D1); character: CN display name (D1)
    5. Rating, content labels, logo or photo, 待補充 mark written
    6. Commit
3. Autofill (D4)

- Names typed into a media entry's credit fields: found → that record used, the role or scope added; not found → created (R11)

Modify (Save: whole record; inline edits on the detail page: partial update):

1. Fixed-choice values checked, changed ones only (R8); at least one name (R4); photo fallback names a media entry the record is credited or cast on
2. Own columns written
3. Lists replaced whole, rows of gated types hidden from the editor kept: person roles and studio affiliations, publisher scopes, character appearance and trait
4. Ids read from links (D1); character: CN display name (D1)
5. Rating, content labels, logo or photo written
6. Commit
7. Save & Replace: Autofill (D4)

## Group save

Add and Modify (edit pages send the whole record, PUT; inline edits PATCH):

1. Page checks (P1): duplicate warning (quick name check, as media entries); franchise: a collection typed, not picked → new collection dialog, as the franchise dialog; Cancel stops
2. Checks on the server (422, nothing written):
    - Every group: at least one name (R4)
    - Franchise: at least one type, each one of the 12 franchise types (a stored retired one kept), all of one family, the family of every media entry it holds (R1)
    - Series: a franchise, named by id, that exists; no name shared with another series of that franchise (R1, R2)
3. Columns written; last-modified time stamped (collection, franchise, series)
4. Franchise: a gated franchise type (H-Comic, Hentai) → its label added (R9)
5. Built-in orders of the groups it touches rebuilt (D1): a franchise moved to another collection, a collection's "no built-in orders" changed
6. Rating and expectation, content labels, 待補充 mark written
7. Commit

- Nothing fetched, no Autofill

## Other saves

- Rules with their own sections: list rows, tracker (R12); ratings (R13); game copies (R14); relations (R15); orders (R16); notes, quotes, memes (R17); requests, Needs Work, announcements (R18); options (R8)

## Which saves run Autofill

- Add (every media type; studio, publisher, person, character): Autofill runs after the save commits
- Modify: Save & Replace runs Autofill after the save; Save does not (same types)
- Collection, franchise, series: never
- Add / Modify on an error: yellow "Saved, but autofill failed: … - run Autofill later."
