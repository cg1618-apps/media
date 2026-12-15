# D3. Post-processing, Sync, Calculate All

## Post-processing

- Runs on, every media type: every save (Add, Modify); Fill and Replace (every media entry of the type, after the fetches, also when none were fetched); Calculate (every media entry); Autofill (that media entry: Autofill button, Save & Replace, after Add)
- Parts, in order, each on the types the table marks (D1):
    1. Count cleanup
    2. Bahamut link marked available
    3. Season from Japanese release month
    4. Season part from name
    5. "Season 1" when it is the franchise's only one
    6. SteamDB link from the Steam appid
    7. Anime Movie ONA dates
    8. Status default
    9. Completion agreement: every type, every list row of the media entry; media entry with no known total skipped
- Completes list rows only through Completion agreement

| Type | Counts cleaned up | Bahamut link marked available | Season from Japanese release month | Season part from name | Season part set to "Season 1" when it is the only one | Other |
| --- | --- | --- | --- | --- | --- | --- |
| Anime | episodes, previous episodes, special-episode number | yes | TV only | TV and ONA | TV, only TV anime in the franchise | — |
| Anime Movie | — | yes | — | — | — | ONA: JP and TW release dates made equal |
| Movie | — | — | — | — | — | — |
| TV Show | episodes | — | — | TV | only TV show in the franchise | — |
| Cartoon | episodes | — | — | TV | TV, only TV cartoon in the franchise | — |
| Manga | volumes, chapters | — | — | — | — | — |
| Book | volumes (original, TW), arcs, chapters | — | — | — | — | — |
| Comic | issues | — | — | — | — | — |
| Game | achievements (earned, total) | — | — | — | — | SteamDB link from the Steam appid |
| H-Comic | pages, chapters, chapters behind | — | — | — | — | — |
| Hentai | episodes | — | — | — | — | — |
| H-Game | achievements (earned, total) | — | — | — | — | SteamDB link from the Steam appid |

## Sync, per type

- Runs on: Save (part of sync based on what type is being saved, see the table below), Calculate (step 4, below); Fill and Replace, as their after-steps; every type has its own
- Tag scopes: once per run, after the last type's Sync (D1)

| Sync | Parts, in order (D1) |
| --- | --- |
| Anime | seasonal rows; tag scopes; size groups; built-in orders; labels |
| Movie, TV Show, Cartoon, Comic | tag scopes; size groups; built-in orders; labels |
| Anime Movie, Manga, Game, Hentai, H-Game | tag scopes; built-in orders; labels |
| Book | tag scopes; book totals and reader's position; built-in orders; labels |
| H-Comic | tag scopes; H-Comic region columns; built-in orders; labels |


## Calculate All: steps, in order

- Runs on: its button (Calculate & Fix); after a Control Center Fill or Replace of one type that ends Success or Partial; at the end of Fill All / Replace All, before their Backup, when no type crashed; after a Pull (Pull All or an area) that neither crashed nor left tabs unread (rows not restored or ambiguous names still trigger it). Never after a save or Autofill
- Started by a Fill, Replace or Pull: logged as its own run, trigger Auto; part of that run, so not refused as "already running"
- Started by a one-type Fill or Replace: runs on the server in the background, as Backup does, with its own Auto log row; leaving the page or Force Stop does not stop it; the page shows "Calculating…" until it ends

1. Ids read from links: every media entry, person, studio, character (D1)
2. Post-processing: every media type, every entry; then previous-episode counts for every anime franchise (Post-processing, above; D1)
3. Seed Sequel Relations (R15)
4. Sync: every type's (Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game, H-Comic, Hentai, H-Game); Cast; Display Names

- Each step its own log row under the Calculate All row; Details carry sequel counts, the no-owner line, cast and display-name counts
- Seeded sequels: toast and log report relations created, franchises given sequels, groups skipped for a tie
- Book sync, no installation owner: the count reported by name in the toast and the log
- Failed step: its uncommitted changes rolled back, row logged Failed, run stops; Calculate All logged Failed "\<step\>: \<error\>"
- Each step one transaction: a failed step keeps none of its own changes; the steps before it stay
- Success toast: "Full calculation complete. Created N sequel relation(s) in M franchise(s); K group(s) skipped (tied season/part)." + the no-owner line
- Failure toast: "Calculate All failed: \<step\>: \<error\>", as the log reads
- Button spins; no other progress
- Refused while a Fill, Replace, Pull, Backup or another Calculate runs: the "already running" refusal (409) Backup and Pull use; Calculate & Review too

## Calculate & Review: steps, in order

1. Calculate All's work steps: Ids read from links, Post-processing, Seed Sequel Relations, Sync (above)
2. Every D2 run and check, list only: nothing removed, set or marked
3. Pop-up "Review summary": the three Calculate & Fix groups (P3), a count per logic

| Logic | Count |
| --- | --- |
| Data Completeness | one number per tier |
| Media entries without a known total | media entries (finished, not finished: two numbers) |
| Music To Track | anime |
| Remove Uncast Characters | characters |
| Seasonal Rows No Anime Holds | rows |
| Check & Download Covers | missing, not linked, orphaned (three numbers) |
| Single-Entry Groups | groups (franchise, series, collection) |
| MAL names not matched | names (none found, several found: two numbers) |
| Free Games With a List Price | games |
| Bought Copies Without a List Price | copies |
| Not-Needed Note Sections With Rows | sections |
| Find Duplicates | duplicate groups |
| Clean Orphans | local rows the sheet no longer names; sheet unreadable or a tab empty → "Sheet unreadable" in place of the count, the rest of the summary unaffected |
| Each check | rows |

- A count above 0 opens that logic's own pop-up (D2), its list and actions as from its button; 0 greyed, not clickable
- Closing that pop-up returns to the summary; a logic acted on is counted again
- Counts hide what the pop-ups hide (gated rows for a viewer who cannot see them)
- One log row "Calculate & Review"; each work step an operation, as Calculate All; the counts in its Details
