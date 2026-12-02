# An area Pull takes its parents whole and never another entry type

Pull restores either the whole sheet or one **area** - an entry type, the
grouping tiers, the order lists, the options, the system configs or the
seasons (`app/services/pipelines/areas.py`). An area pulls its parent tabs
whole, its own tabs, and its child tabs filtered to the rows that cite its
rows. What exactly counts as a parent is the part a reader could reasonably
have chosen differently.

- **Parents are every tab the own AND child tabs cite, transitively.** A
  child row that cites a parent this database lacks fails its tab's commit or
  is skipped, so restoring an anime's castings means restoring the
  characters, and restoring its list rows means restoring the accounts. So an
  entry area also pulls `Users`, `Character`, `Character Identity`, `Person`,
  `Studio`, `Publisher`, `System Options`, the tiers and the order lists and
  sections its order items sit in.
- **`Media` and the entry tabs are never pulled as a parent.** `Media` whole
  would add a `media` row for every entry of every type with no entry row
  behind it, and another type's entries are that type's own area. A child
  row citing an entry this database lacks is reported, as in Pull All.
- **Areas name their children; the links filter them.** Which tabs hang off
  an area is declared per area (an h-game takes the Game Copy and choice
  tabs, a book its units), while which ROWS of each are kept comes from the
  per-tab `parents` declarations that the restore-order test holds to the
  models' foreign keys. A tab that is only ever a child (Note, Quote, Order
  Item outside the order lists) is not offered as an area: pulled alone it
  could not bring its parents with it.

Rejected:

- **Only the own tab's direct parents.** Smaller, but a child row whose own
  parent is missing - a casting's character, a favourite's account - would
  fail its tab instead of restoring.
- **Deriving the children from the foreign keys alone.** Every tier is a
  parent of `media`, so the Groups area would have pulled every entry of
  every type, and the vocabulary a parent of Media Source.
- **Keeping the single-tab Pull.** A child tab pulled on its own restored
  rows whose parents might not be there, and a parent tab pulled on its own
  left its children stale.
