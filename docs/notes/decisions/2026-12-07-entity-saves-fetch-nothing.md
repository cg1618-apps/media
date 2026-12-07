# A person, character, studio or publisher save fetches nothing

`POST`, `PUT` and `PATCH` on a person, character, studio or publisher write
the record and derive its source ids from its links; none asks MAL, TMDB or
IGDB. The Add page runs the record's Autofill after the save, when the saved
record has a source link; Modify's Save fetches nothing and Save & Replace
runs Autofill. A failed Autofill is reported as a media entry's is: "Saved,
but autofill failed: … - run Autofill later."

## Why

Media entries already worked this way, and the entity routes were the
exception: a studio's save fetched from MAL while a column was blank, a
person's or character's create fetched from MAL and TMDB inside the request.
A fetch inside a save swallowed its failure to keep the save from failing,
so a dead source left a record unenriched with no word to the editor, and a
slow one held the save open. Fetching after the save, through the same
route Autofill & update uses, makes the failure visible and the save fast,
and gives one place where an entity is filled.

The Add page autofills the record the POST answered with, including one
that already existed under the typed name: that record may be the one the
editor meant to complete, and Autofill fills blank fields only.

The inline quick-create from a media entry form (`ensureSourceValues`) runs
no Autofill: it is a by-product of saving the media entry, and the Fill
pipelines complete those records later.

## Rejected

- **Fetching inside the create only (the person and character rule before).**
  The failure is still swallowed, and the rule differs from the media entry
  routes for no reason a reader can see.
- **Autofilling only a record the POST created.** The editor cannot tell from
  the toast which it was, and a record that already existed is exactly the
  one most likely to have blanks worth filling.
