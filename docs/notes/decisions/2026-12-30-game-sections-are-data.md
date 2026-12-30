# A game's own note sections are data, not registry entries

The registry (`NOTE_SECTIONS`) holds sections that many games share. A game's
special system fits none of them, and two such systems rarely have the same
fields. So a game defines its own sections on the page, and the definition is a
row of `game_note_section`.

**The rows stay in `note`.** A definition is turned into a `NoteSection`, so
validation, marks, grouping and reordering are the registry's own code. A table
of its own for the rows would have needed all of that again.

**The link is the section key, `custom:<id>`, not a foreign key.** `section`
already says where a row belongs; a column beside it could disagree. The price
is that the delete route removes the rows itself.

**A removed field is hidden, not dropped**, because its values are typed by
hand and one press should not lose them.

Rejected:

- **One general section for every game** (group, name, remark, links). It gives
  every system the same fields, and puts several systems in one list.
- **A section per game in the registry.** Each new system, and each new field
  on one, would need a code change and a release.
