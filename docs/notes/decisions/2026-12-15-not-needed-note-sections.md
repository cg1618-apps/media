# Not needed note sections are the game's, set in the Modify tab's cards

How the marks behave is [systems/notes/groups.md](../../systems/notes/groups.md#not-needed-sections);
this file keeps why they are built this way.

## A JSONB column on the game's own table

The marks are `note_section_marks` on `games` and `h_game`, holding only the
marked sections, as `field_marks` holds the Does not exist marks. That is the
house precedent for "a few flags per media entry, keyed by a name the registry
owns", and it travels on Sheets as one more column of the tab beside the rows
it describes, with no tab of its own and no Pull ordering to get right.

Rejected: a `note_section_mark` table, one row per game and section. It would
need its own Sheets tab, a Pull step that resolves the game by natural key,
and cascade rules, for data that is never queried across games except by the
Control Center's check, which reads every marked game anyway. Rejected too: a
mark on each `note` row, which cannot mark a section that holds no rows - the
very case Mark empty sections exists for.

## The mark hides for everyone, so it is the catalogue's

The owner asked for sections a game does not need to disappear from its
detail page. A per-viewer mark would hide them from one reader only and need
every reader to repeat it, so the mark is the game's and `manage.catalog`
writes it, as it writes the catalogue's notes.

## The toggles sit on the Modify tab's own section cards

The Modify tab already draws the game's whole notes page (Structured Notes),
one card per section. A Not needed toggle in each card's header puts the mark
beside what it hides, and a marked section stays on the tab with the toggle
pressed, so it can be unmarked.

Rejected: a separate "Note sections" list in the Modify form. It would name
every section a second time, a few hundred pixels from the card it describes.

## Empty is the server's question

"Empty" counts every row the game holds in a section - every account's
personal rows, and the quotes and memes of the two external sections - which
the browser cannot see: it reads only its viewer's own personal rows. So Mark
empty sections asks the server rather than marking whatever looks empty on
screen, and the Control Center's check counts the same way.

## The form's Save writes the marks

A mark is a fact about the game, like the fields above it, so it is saved as
they are: in the one request, kept or dropped with the rest (D5). A toggle that
wrote at once left the page in two halves, one that Save governed and one that
it did not, with nothing on screen to say which was which. Note rows stay
immediate, because they are records of their own and save the same way on the
detail page.

The form sends the set only when it changed it. Sending it always would let a
form loaded before the Control Center cleared a mark put that mark back on an
unrelated save.

The write key is `not_needed_sections`, a list of keys, and not the
response's `note_section_marks`. A body that sends back the response as it was
read therefore still writes nothing, and the stored value's shape stays the
server's.

## The check is counted by Calculate & Review, not run by Calculate All

The owner asked for the check to run "in calculate and review". Calculate &
Review is where every Calculate & Fix check is counted, and Calculate All runs
work steps only - no check runs from it or from a save (P3). Adding it to
`REVIEW_LOGICS` gives it a count in the Review summary and in that run's log
Details, beside every other check. It has a per-row action (Clear mark), so its
button sits with the runs, after the game price checks, rather than with the
read-only checks.
