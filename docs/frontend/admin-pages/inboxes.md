# Data history, request inbox and needs work

Last verified: 2026-12-16

## /data-history (`DataHistory.jsx`)

Two lists, each eight to a page:

- **Recent adds and edits** - `GET /api/system/history`, the newest 50 adds and
  edits across every media type, group (collection, franchise, series) and
  entity (studio, publisher, person, character), newest first. Each row: time,
  Added or Edited, type, CN and EN name; a row opens the record's page. Not
  filtered by the viewer's mode, so the admin account sees it too.
- **Recently deleted records** - `GET /api/system/deleted`, the newest 50 rows of
  `deleted_record`: the groups, media entries and entities (person, character,
  character identity, studio, publisher) deleted by Delete, a merge's loser,
  Remove Uncast or Clean Orphans; a deleted identity shows its character, a
  deleted entry its franchise and series. A row's × asks to confirm, then
  deletes it (`DELETE /api/system/deleted/{id}`), and **Clear Old** keeps the
  five newest.

## /request-inbox (`RequestInbox.jsx`)

Rules:
[P4](../../business-logic/P4-reading-pages.md#reporting-a-problem-and-handling-requests).

The handler's side of requests and reports
([systems/requests.md](../../systems/requests.md)), over
`GET /api/requests?status=`. The route asks `manage.requests` — super and the
admin, each by lock — and so does its **Inbox** row in the System tab.

- **Status filter**: Open, Done, Declined, All. The page opens on Open.
- **Table**: kind, who filed it ("deleted account" when `author_username` is
  null), what it is about (`RequestTarget`, as on My requests), description,
  remark, status, response, who handled it and when, and the filing date.
- **Done** and **Decline** on an open row ask in a dialog holding an optional
  response, then `PUT /api/requests/{id}/status` with `{status, response}` (an
  empty response is sent as null). **Reopen** on a done or declined row sends
  `{status: "open"}` straight away, which lets the author edit the request
  again.
- **Delete** asks in `ConfirmModal` before `DELETE /api/requests/{id}`; the
  server keeps no other record of it.

Outcomes are toasts. No page reads `GET /api/requests/summary`; the dashboard's
counts come from `GET /api/dashboard/summary`.

## /needs-work (`NeedsWork.jsx`)

Rules: [P4](../../business-logic/P4-reading-pages.md#needs-work-待補充-marks).

待補充 Needs Work: every media entry and group the session may see whose data is
not complete yet - a sequel not added, names missing, an official name not
released. The list is narrowed by the viewer's access mode
([authorization/writes-and-notes.md](../../authorization/writes-and-notes.md#accepted-residuals)).

The route asks `manage.requests`, the inbox's key - super and the admin - and so
does its **待補充** row in the System tab. Server side:
[api/requests.md](../../api/requests.md#needs-work--apineeds-work).

**A section per common note, then Other, then No note** (`needsWorkSections` in
`lib/needsWork.js`):

- A note equal to one of the `Needs Work Note` option values gets its own
  section, in the option's sort order; a common note no mark carries has none.
- Every other note - custom text - goes into one **Other** section, marks
  sharing a note adjacent, and only that section has a **Note** column showing
  each row's own note.
- The marks with no note come last, in **No note**.
- If the common notes fail to load, every noted mark is listed under Other.

Each section is a table of type, name (a link to the owner's page - a series
too, at `/series/<uuid>`), the note in Other, and when it was marked.

- **Edit note** opens a dialog with the note field, then
  `PUT /api/needs-work/{owner_type}/{owner_id}` with `{note}` - a blank note is
  sent as null and lands the row in No note; a common note moves it to that
  note's section, any other note to Other.
- **Clear** asks in `ConfirmModal` before
  `DELETE /api/needs-work/{owner_type}/{owner_id}`.
- Empty: "Nothing is marked", pointing at the badge on a record's page and at Add
  and Modify.

### Where a mark is set

- On `/add`, as [a field of the form](add-saving.md#待補充-needs-work) saved by
  the create.
- On `/modify`, as [the same field](modify.md#待補充-needs-work), saved by
  **Save**.
- From the **badge** (`components/needs-work/NeedsWorkBadge.jsx`) on the fifteen
  owner pages - the twelve media detail pages and the collection, franchise and
  series hubs - beside **Report a problem**.

This page changes its note and clears it.

The badge reads 待補充 and the note while the owner is marked, and a dashed **+
待補充** while it is not. Either opens a popover holding `NeedsWorkControl`,
which writes the mark the moment it is toggled, and a link here; a click outside
it or Escape closes it. It is drawn only for a `manage.requests` holder, once
the mark has been read; it asks `GET /api/needs-work/{owner_type}/{owner_id}`
for nobody else.

### The note field

`components/needs-work/NeedsWorkNoteInput.jsx` is the same in all three places
and in this page's Edit note: the values of the `Needs Work Note` option category
- common notes, curated on the System Option tab's
[Common Options](add-system-tabs.md#options-tab) sub-tab - as chips ("Common
notes"; clicking the pressed chip clears), above a text box suggesting the same
values and nothing else. The notes other marks carry are not suggested: a note
typed that is not a common note is stored as typed, and is never added to the
category.
