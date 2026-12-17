# Business logic

What the system does: every rule, data-control step and page behaviour. The
other pages in `docs/` say how it is built (tables, endpoints, code paths,
components) and point here for what.

## Files

- `R01` … `R18`: rules, true whichever path saves (Add, Modify, Pull, Fill / Replace, Calculate)
    - `R01-catalogue-structure.md`, `R02-duplicates-and-uniqueness.md`, `R03-data-completeness.md`, `R04-deleting.md`, `R05-names-shown.md`, `R06-dates-and-seasons.md`, `R07-counts-and-totals.md`, `R08-fixed-choices-and-options.md`, `R09-labels-and-gated-types.md`, `R10-images.md`, `R11-people-characters-credits.md`, `R12-personal-tracking.md`, `R13-ratings.md`, `R14-game-copies-and-prices.md`, `R15-relations.md`, `R16-orders.md`, `R17-notes-quotes-memes.md`, `R18-requests-needs-work-announcements.md`
    - `R03-data-completeness/`: the fields each type needs, `screen-types.md` and `reading-and-games.md`
- `D1` … `D7`: data control, true whichever screen starts it
    - `D1-logic-that-does-work.md`: derivations and syncs, part by part
    - `D2-will-create-reviewable-results.md`: runs and checks that report for review
    - `D3-post-processing-sync-calculate-all.md`: post-processing, Sync, Calculate All, Calculate & Review
    - `D4-autofill-fill-and-replace.md`: fetching from external sources
    - `D5-saves.md`: what one save does
    - `D6-google-sheet.md`: Backup, Pull All, area Pull
    - `D7-running-and-logging.md`: running, stopping, the Data Control log
- `P1` … `P4`: pages, what a screen shows or does
    - `P1-add-modify-delete.md`, `P2-editors.md`, `P3-control-center.md`, `P4-reading-pages.md`
    - `P4-reading-pages/entries-and-groups.md`: the media entry page, group and entity pages, orders
- `access.md`: every access rule, hidden ones included: sign-in, accounts, roles, access modes, who sees what; the user's view of it is `../viewers.md` and `../account.md`
    - `access/roles-and-visibility.md`: what each role may do, what each mode shows, per record type

Rule or page: still true if the page or button did not exist (data arriving by
Pull, Fill, Calculate) → rule; otherwise page.
