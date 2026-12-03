# Fill reads the genre fields first, and clears settled source values

Fill used to select a media entry for its genres while no value of its source
was recorded, and kept every recorded value for good. Two things followed: a
media entry whose genres were set by hand was still fetched once to record
values nobody needed, and a media entry stayed fetchable on nothing but the
absence of rows, which said nothing about whether it had genres. The rules as
they stand are [systems/aliases.md](../../systems/aliases.md#tagging-fill-and-replace).

## The fields decide first, the source values second

Fill asks a source for a media entry's genres only while every field source
values fill is empty - Genre Main, Genre Sub and Label; on a game Game Genre,
Game Theme, Game Mode and Game Platform - and no value of that source is
recorded. A tag in any of the fields means the media entry has its genres,
however it got them. A recorded value means the source was asked and
something is waiting on review, so asking again would only bump
`last_seen_at`.

A game's Label is not among its four: its labels (3A, GOTY, indie) are
hand-set judgements IGDB does not return, so a game holding only a label
still has no genres.

Rejected:

- **Reading the fields alone.** A media entry whose values are all pending
  has empty fields and would be fetched on every Fill until the review was
  done, for an answer already recorded.
- **Folding the fields into the per-type completeness checks**
  (`has_missing_values_*`). Those decide every column Fill fills; the owner
  keeps Fill's column checks as they are, and a genre field an alias cannot
  fill yet would make a media entry "incomplete" forever.

## Settled values are deleted, at Fill

Once every recorded value of a media entry is mapped or blocked for its type,
its `source_value` rows are deleted; a media entry with one pending value
keeps them all. The deletion runs in `run_fill`, before the selection, for the
type being filled (`clear_settled_source_values`).

Why at Fill:

- **Fill is the only reader the rows' presence matters to.** The review page
  reads only pending values, which are never cleared.
- **A value is settled in many places.** The review page's Map, New option and
  Block, the option form, the Alias tab, a Pull of the alias tab and a data
  migration can each settle a value. Clearing in each would be five call sites
  to keep in step; clearing where the rows are read is one, and sees all of
  them.

Rejected:

- **Clearing in the review actions.** It misses every other way a value is
  settled, and a value settled through the option form would keep its media
  entry out of Fill for good.
- **Keeping the rows and resolving them at selection.** Fill would then
  resolve every recorded value of every media entry on every run to learn what
  the fields already say once the review has tagged them.

Accepted consequences, as the owner decided them: a media entry whose source
returns nothing, or only blocked values, is asked again on every Fill; and a
value remapped or unblocked after its media entry was cleared reaches it only
through Replace, which records and resolves again.
