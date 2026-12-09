# Every Add and Modify save is one request and one commit

A media entry's Add (`POST`) and Modify (`PUT`) carry everything the form
saves - the columns, the credits and tags, the cast, the cover picked before
the media entry existed, the 待補充 mark and the content labels - and the
server writes all of it in one commit, the labels last. A collection's,
franchise's or series' save carries its rating, mark and labels the same
way; a studio's, publisher's, person's or character's its rating and image.
Any refusal saves nothing. Autofill stays a separate step after the save.

## Why

A save that is a sequence of requests fails part-way. The page wrote the
media entry, then its cover, its new vocabulary values and people, its
credits, its cast, its rating, its mark and its labels, each a request of its
own, and a refusal or a network failure at any step left a record saved
with the rest missing - a media entry with no credits, a group with its
labels unwritten - and a toast that said which half had gone. The editor
then had to work out what was stored and finish it by hand. One commit
makes the outcome binary: the whole form is stored, or nothing is and the
form still holds it to fix and save again.

The content labels go last inside the commit because a label can hide the
record from the editor's own mode; in one commit nothing after them can be
refused for it.

Autofill stays outside: it asks external sources, which are slow and fail on
their own, and a save that waited on them would be held open by a dead
source. The save stands whatever Autofill answers.

Rejected:

- **Keeping the sequence and reporting each failed step.** It names the
  half-saved record; it does not prevent it.
- **Undoing the earlier steps when a later one fails.** Every step would need
  an inverse, a create among them, and an undo can fail too.

## A studio, publisher or person Add refuses a known name

The Add route of a studio, publisher or person refuses a first name a record
of that kind already answers to, with a 422 naming it, and the page links to
that record. A name typed into a media entry's credit field is still found
or created (`resolve_*`).

The Add route was find-or-create only because the page created a typed
credit name through it before saving the media entry. With the credits
written inside the media entry's save, the route is the Add page's alone,
and there a known name means the editor is about to add a record that
exists: answering with the existing one hid that and left the form's other
fields unsaved without a word. A credit field is the opposite case: the
editor names someone, and one spelling of one person, studio or publisher is
one record, so matching it is what keeps their credits together.

Rejected: **find-or-create on Add as well**, which returned the existing
record silently and dropped the form's own values.

## The cast editor creates nothing until the save

A character, identity or seiyuu typed into the cast editor or brought in by
the MAL import is only marked new on its row; the save creates it, inside
the media entry's commit, after asking how to create the new characters
(Quick create, or Fill in details). The MAL import writes nothing.

Creating them as they were picked left records behind whenever the editor
cancelled, removed the row or the save failed: characters with no casting,
seiyuu credited on nothing, which then had to be found and removed.
Creating them in the save means a record exists only if the cast that names
it was saved. Asking about the characters at the save, once for all of them,
replaces a creation nobody reviewed with one the editor confirms; identities
and seiyuu are created without asking because their row already says all
they hold.

Rejected: **a pop-up per character as it is typed** - it creates on the spot
again, and interrupts the cast being built.

## Every media entry's franchise is required; only Pull searches by name

Add and Modify refuse a media entry with no franchise, on every type, and
name it by id: a franchise typed on the form is matched against the existing
ones by name, offered as Use existing or Create new, and created before the
save if asked. Add and Modify never find a franchise from the media entry's
own names.

A name search on Add and Modify would pick or created a franchise the editor
never saw: a media entry saved with the franchise left blank would land in
whichever franchise shared a name with it, or in a new one named after it.
Asking on the page puts the choice in front of the editor. Pull keeps the
name search, because a sheet row carries a franchise as text and nobody is
there to ask; it reports what it could not settle.

Rejected: **a server default of creating a franchise from the media entry's
names** - it is the silent choice this removes.

## The Related box on Modify is part of the record's save

On the franchise, series, studio and publisher Modify pages the Related box
holds its changes and the record's Save sends the whole related list in its
one request, written by `peer_relation` - the only writer of the three
relation tables - inside the same commit. Saving it on its own button would
make one Modify page two saves: a refused record save could leave relations
written, and an edit could be lost or half-kept depending on which button
was pressed last. The detail pages keep the box's own Save and
`PUT /{id}/related`, since there the box is the only thing being edited.

Rejected: **dropping `PUT /{id}/related`** - the detail pages still edit
through it. **Sending only the changed rows** - the list is small, and a
whole list is what the box's endpoint already takes, so one rule serves both.
