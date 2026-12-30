# D6. Google Sheet

## Backup: database → Google Sheet

1. Refused while another Backup, a Pull, or a Fill, Replace or Calculate runs (D7), across every browser and the nightly job
2. Media table empty → the whole Backup refused (not this installation's database)
3. Backup Info tab: "started at" written before the first tab
4. Per tab, in Pull's order (69 tabs): read the table's rows (Users: pending registrations left out); drop columns that do not travel between databases (password hash, role id, session counter, entry media type, option id) and write a portable stand-in instead (role name, username, display name, option category + value); entry tabs add one column per credit role and tag field; Character adds its tag columns
5. Table empty here while its sheet tab holds rows → that tab skipped, warned; the rest still written
6. Overwrite the sheet tab: new rows written from the top, old rows left below them cleared
7. Sheet tabs not on the tab list deleted
8. Backup Info tab: "completed at" and the skipped-tab count written after the last tab
9. Log row: Success; a tab skipped → Partial, yellow "Backup completed with warnings: n tab(s) skipped …"; Failed with the error

- Started from: Push All Data (Manual), the end of Fill All / Replace All (Auto), the nightly job on the box (Auto)
- Runs on the server to the end; leaving the page does not stop it
- Every column Backup writes is read back by Pull (one round-trip test over every tab)
- Failure part-way → Backup Info says started, not completed; Pull refuses that sheet

## Pull All: Google Sheet → database, every tab

1. Refused while another Pull, a Backup, or a Fill, Replace or Calculate runs (D7); refused when Backup Info says the last Backup started and did not complete; no Backup Info tab → pulled, warned
2. Pull every tab, in order (69 tabs): Users, the option tabs, Content Label, people, companies, characters, configs, groups, user ratings, Media, the 12 entry tabs, book units, game copies, choices and note sections, lists, orders, relations, plan-next, quotes, casting, memes, favourites, notes, Needs Work, Resources, Media Source, the four label link tabs, Seasonal
3. A tab Google will not return → noted, the run goes on
4. Any other tab error → the run stops; tabs pulled before it stay restored; that tab's rows rolled back
5. After all tabs: franchises still typed ACG (a retired type) retyped by the entries they hold; old remarks stashed during the Pull turned into Remark notes [rule → R1, R17]
6. Log row and screen: crash or a tab unread → Failed; rows not restored, franchise / series / collection links left empty, content ratings not on their list, ambiguous credit names, tabs skipped for want of admin.authz, no Backup Info → Partial, yellow "Pull completed with warnings: …", each named; otherwise Success, "Pull complete."

- Updates and inserts only (upsert): local rows the sheet lacks are never deleted (Clean Orphans does that, D2)
- People / studios / publishers the Pull created: row still Success, each named in Details
- Nothing derived during the Pull; a Pull that neither crashed nor left tabs unread → Calculate All runs after it (D3), trigger Auto, also when rows were not restored or names were ambiguous; a crash or unread tabs → derived values wait for the next Calculate All

## Pull an area: Google Sheet → database, one area

- Areas: each media type; Groups; Order lists; Options; System Configs; Seasonal. A gated type's area offered only to a session that may see the type
- Unknown area → refused before anything starts; refused while a Pull, a Backup, or a Fill, Replace or Calculate runs (D7)
- Tabs, in Pull All's order:
    1. Parent tabs whole: every tab the area's rows point at, directly or through another parent; never Media or another type's tab
    2. The area's own tabs whole; a media type's area: Media filtered to that type
    3. Child tabs filtered to the rows that point at a row the area kept (an entry's lists, orders, relations, plan-next, quotes, casting, memes, favourites, notes, Needs Work, sources, labels; a group's relations, ratings, plan-next, notes, labels)
- A child row pointing at a media entry this database lacks: skipped and reported, as in Pull All
- After all tabs, log row, screen, Calculate All after: as Pull All

## Each tab, in Pull All or an area Pull

1. Label / account tab without admin.authz: skipped, yellow toast, log row Skipped
4. Read the tab; unreadable → Failed; header row only → Success, 0 rows; a Game Choice Edge tab still carrying a kind, title or option column (backed up while a choice was an edge) → refused whole, Failed
5. Game, H-Game, Note rows sorted parent first (a DLC after its base game, a note after its parent note)
6. Per row: old (legacy) values translated; content rating unknown → unrestricted, named in the details; other values stored as they arrive, on their list or not (R8); only the sheet's columns written (a blank cell clears the field); renamed headers read into their new columns; links to other records found by name or natural key, i.e. identifying fields other than the id (table); local row found by id, else natural key, else (row has no id) by EN or CN name → updated, or inserted when none found; credits and tags read from their columns, names found or created
7. Save the tab in one go; any failure rolls back every row of the tab, log row Failed
8. After-steps for the tab pulled: H-Comic: fields its region does not use cleared; gated types: content labels re-synced; Franchise: retired ACG type split; label tags reconciled; stashed remarks turned into Remark notes [rule → R9, R1, R17]
9. Log row: Success with rows added and updated; rows skipped or links unresolved → Partial, each named

- A tab is read under its current name only; an older sheet whose tab carries a retired name (Novel, Novel Unit, Studio Relation, Watch Order …) has that tab renamed by hand first
- Unknown header → reported as unresolved
- Ambiguous credit name → that link skipped, reported

| Sheet tab or cell | Local record found by | When not found |
|---|---|---|
| Users | Role by name | Row skipped, reported; an admin is never the owner; invalid mode pair keeps the local one |
| Content Label | Label key the code knows | Skipped, reported |
| User Media List, User Highlight Group Order | Username; entry by type + public id | Skipped, reported |
| Plan Next, Seasonal, Order Follow, Order Follow Skip, User Rating, User Book Unit Rating, Note Mark, User Favorite | Username; no username column → installation owner | Skipped, reported |
| Note, Meme, Quote | Author by username | Installation owner |
| Game Copy, Game Choice Mark | Always the installation owner | — |
| Media Relation | Both entries it links | Skipped, reported |
| Media Source option | Category + value | Skipped, counted and named as a warning |
| Child row whose parent id comes from another database | Parent's natural key | Skipped, counted and named as a warning |
| Resources | Checked first for rows that would make the save fail | Refused up front, reported |

- Rows for the entry's franchise cell, Anime's franchise cell, the franchise's collection and the series name: R1
- Installation owner (receives the owner-filed rows): the account flagged as owner, else the first active account that is not admin, guest or shared; none → owner-filed rows skipped and counted
