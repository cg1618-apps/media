# P3. Control Center

## Links at the top of the Control Center

- Data History

## Calculate & Fix block

- Calculate All, then one button per run and check that creates reviewable results (D2); nothing else
- Every check has its own button and is counted by Calculate & Review; none runs from Calculate All or a save (D3)
- Three groups, in order:
    1. Calculate All, Calculate & Review, Data Completeness, Music To Track
    2. The other runs (D2 Runs)
    3. The checks (D2 Checks)
- A button pressed → its results in a pop-up; the pop-up's own actions (Remove Selected, Set Selected to 0, Reviewed - keep) act from there
- No Review Queue page

## Fill and Replace boxes: type lists and messages

- Fill box's type list: Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game, Studio, Publisher, Person (MAL), Person (TMDB), Character, H-Comic, H-Game, Hentai
- Replace box's type list: Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Game, H-Comic, H-Game, Hentai
- Status line "[n/total] Processing: \<entry\>", restarting per type under Fill All / Replace All
- Type done: status line "\<Type\> complete." with counts of entries failed and skipped for a rate limit; log reloads; green toast "Pipeline streaming completed." on a one-type run only
- One-type Fill / Replace ending Success or Partial → "Calculating…" until the Calculate All it starts ends; it runs on the server, so leaving the page or Force Stop does not stop it (D3)
- Fill All / Replace All done: "Fill All and Backup completed." / "Replace All and Backup completed.", plus "N entries failed; their names are in the log."; the run's one toast, none per type
- Fill / Replace crash: red status line "Error: …", red toast, log reloads; Fill All / Replace All whose closing Backup fails: red toast with the Backup error, log reloads
- Replace with no linked entries: Success row with 0 rows; ends as a finished run (status line, toast, log reload)

## Pull and Push boxes: tab lists and messages

- Pull All button, and an area picker with its Pull button: each media type the session may see, Groups, Order lists, Options, System Configs, Seasonal (D6)
- People, studios, characters, accounts: pulled from the page only by Pull All
- While a Pull runs: button spins and counts tabs (n / 67); both Pull buttons disabled
- Push All Data = Backup, logged with trigger Manual; button counts tabs (n / 67)

| Outcome | Pull message | Push message |
|---|---|---|
| Done | Green "Pull complete." | Green "All tabs backed up to Google Sheets" |
| Done, rows not restored or ambiguous names | Green "Pull complete."; Pull row Failed | — |
| Done, label / account tabs skipped | Green; skip in Details only | — |
| Tab Google would not serve | Red "Pull failed: Full Pull Pipeline incomplete. Tabs not pulled: …" | — |
| Other error | Red "Pull failed: Pull failed on tab \<Tab\>: …" | Red "Backup failed: …" |
| Refused | Yellow, the refusal | Yellow, the refusal |
| Connection lost | Yellow "Lost contact with the pull. It keeps running on the server; …" | Yellow "Lost contact with the backup. …" |

## Confirms and messages

- Calculate All failed → red toast naming the step and its error, as the log
- Check & Download Covers pop-up: each row's type badge = the type the check sends
- Delete All Orphaned Files → confirm with the count, as Delete old logs
- Clean delete → confirm with the count; rows the re-scan spared listed, each with why
- Remove Uncast → dialog lists the names of the uncast identities it deletes
- Exchange-rate update refused → the server's message shown
- x on a log row or on a deleted record → confirm, as Clear Old
