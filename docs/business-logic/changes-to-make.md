# Changes to make

## Code

- [ ] **Studio and publisher dates checked on save** (R6): founded / defunct get the same date check as release dates (shape and calendar), refused with a 422, not a database error
- [ ] **Season / part from the names** (R6): TV and ONA anime, TV Show and Cartoon of type TV; read EN, then Roman, then CN, the first match used; EN, Roman: "Season N", "Nst / Nnd / Nrd / Nth Season" → Season N, "Part N", "Cour N" → Part N; CN: 第N季 → Season N, 上半 → Part 1, 下半 → Part 2, 第N部分 → Part N, N in digits or Chinese numerals (conversion to build); stored as "Season N", "Part N" or "Season N Part M"; run by Calculate All; sorting reads Cour as Part
- [ ] **Current season: Next and Set manually** (R6, P3): Control Center shows the current season, Next (following season; FAL → WIN of the next year; none stored → the season after today's) and Set manually (pop-up with the season and year form); server accepts only WIN / SPR / SUM / FAL + a 4-digit year; the change is logged
- [ ] **Seasonal rows and counts** (R6): seasons and counts from every airing type (OVA included); a person's counts recounted when their list changes; rating a season creates the row when missing; a check removes rows whose season no anime holds, with zero counts and no rating, its own Control Center button for now
- [ ] **Future releases: date fallback; Movies tab** (R6, P4): Future Releases page and the Plan page's future releases read "not released" as orders do (status, else a main release date after today); Movies tab lists only films not released, not every film with a USA or TW date; details settled in P4
- [ ] **Fractional counts everywhere** (R7): H-Comic chapters behind and order step episodes take a fraction (schemas, inputs) and follow the − / + step rule; every other count already does
- [ ] **Progress above total refused** (R7, R12): every edit form (Add, Modify, tracker, dashboard stepper) and the server refuse progress above a known total, every type; Pull, Fill, Replace keep it
- [ ] **Check "Progress above total"** (R7, P3): lists list rows above their media entry's known total; its own Control Center button; Calculate All step 7, count in its report
- [ ] **Below 0 refused; count cleanup on every type** (R7, R18): every edit form and the server refuse a negative count, total, previous episodes, runtime, progress, order step episodes or position; count cleanup (negative → 0, not a number / "?" → empty) on every type in Pull, Autofill, Fill, Replace and Calculate All, never on a person's edit; the per-type episode clamp goes
- [ ] **Book arc / chapter totals not derived** (R7): saves and Calculate's Sync: Book stop setting arc total and chapter total from the arc rows; volume-only clearing and the reader's position kept
- [ ] **Previous-episode counts: start and skip** (R7): the Season 1 Part 1 entry gets 0 whatever its spelling ("Part 1", "Cour 1", no number); a group with two entries of the same season and part is skipped, as sequel seeding
- [ ] **Pull stores values as they arrive** (R8, P3): Pull stops replacing a value not on its list with empty or a default (content rating → normal, original / remake → Original, H-Game choices dropped); a value dropped only where the database refuses it; legacy translation kept
- [ ] **Check "Values not on their list"** (R8, P3): lists every fixed-choice value not on its list, every field, checked on Add / Modify or not (media entry or record, field, value, list); tags left out; its own Control Center button; Calculate All step 8, count in its report
- [ ] **Fixed-choice values refused on change** (R8): every edit form and the server refuse a value not on its list on every fixed-choice field, the never-checked ones included (statuses, my rating, airing type and status, release statuses, game type, completion flags, regions, book and comic type, serialization status, game copy fields, franchise type tokens); only a field the save changes is checked; a stored value left as it is does not block the save; Modify marks it "not on its list"; the check names each row's list as editable on /options or fixed in code
- [ ] **Tracker save checked as Modify** (R8): the tracker's save (PATCH) checks each field it carries with Modify's rules (fixed choices, dates, counts), every type; fields it does not carry not re-checked
- [ ] **Book unit kind checked by the server** (R8, R12): a unit kind the book type does not allow refused on save (輕小說 / 小說 volumes; 網路小說 arcs; others volume, story, chapter)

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
