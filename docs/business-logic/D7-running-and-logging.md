# D7. Running and logging

## Which runs are refused while another runs

| Started | While running | Result |
|---|---|---|
| Backup | Backup | Refused: "A backup is already running. Its result will appear in the Data Control log." |
| Backup | Pull | Refused: "A pull is running. Back up once it has finished." |
| Pull | Pull | Refused: "A pull is already running. Its result will appear in the Data Control log." |
| Pull | Backup | Refused: "A backup is running. Pull once it has finished." |
| Fill, Replace, Calculate | Fill, Replace, Calculate, Pull or Backup, from any tab or account | Refused: one pipeline lock across every browser, yellow toast |
| Backup, Pull | Fill, Replace or Calculate | Refused, yellow toast |
| Clean Orphans | Backup or Pull | Refused, yellow toast |

- Any run refused → yellow toast, nothing written, no log row; the lock spans every browser and the nightly job; two started at the same moment → both refused
- The Backup ending Fill All / Replace All holds the same Backup lock; it and the Calculate All a Fill, Replace or Pull starts belong to that run, so never refused by it
- Calculate & Fix buttons disable only themselves while their own request runs

## Force Stop and leaving the page

1. While a Fill or Replace runs, a Force Stop button takes the place of the box's buttons
2. Pressed → the page drops its connection to the run
3. The server notices before the next entry or step; the entry being fetched finishes first
4. Entries already committed stay; the entry in flight rolled back
5. The type's row logged Aborted; under Fill All / Replace All the run row too, and no Backup
6. Status "Pipeline stopped forcefully.", no toast

- Leaving or reloading /system stops a running Fill or Replace the same way
- Backup and Pull have no stop; they run on after the page is left
- The Calculate All a one-type Fill or Replace starts: no stop either (D3)

## Data Control log: run history on the Control Center

- One row per run, newest first, ten per page; a run's operations (each type under Fill All, each tab under Pull All, each Calculate step) counted beside Details, not listed as rows
- Paged from the server; footer "Total Logs: N" counts every run
- Columns: action, sub-action, trigger (Manual from a button; Auto from the nightly backup, the Backup ending Fill All / Replace All, or the Calculate All after a Fill, Replace or Pull), time, status
- Status: Success; Partial (hover counts failed); Aborted; anything else reads Failed, error as hover text
- Details: every operation in order with trigger, time, duration, status, error and stored details (failed entries and reasons, warnings, created entities, skipped tabs, unresolved references)
- x on a row: deletes it and its operations, no confirm
- Clear Old: asks to confirm, keeps the ten newest runs
- Reloads after each run started from this page, and on the refresh icon
- Never logged: Autofill, Current Season, Find Duplicates, the list-only checks, announcements, exchange rates

## Data History page: recent changes and deletes

- Recent adds and edits: one server list across every media type, group and entity, newest 50, eight per page; not filtered by the viewer's mode, so the admin account sees it too
- Recently Deleted Records: records removed by Delete and Clean Orphans (decided, R4: groups, media entries and entities only), eight per page, newest 50 fetched
- x on a record: deletes it, no confirm; Clear Old: confirm, keeps the 5 newest
