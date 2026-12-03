# Source values are kept per entry, and a tag records the alias that gave it

The alias rework sends MAL's and TMDB's genres and themes through the alias
layer IGDB already used, adds a review page for the values no alias resolves,
and lets a value be blocked per media type with a cleanup of what it tagged.
Two storage choices underlie it. The rules as they stand are
[systems/aliases.md](../../systems/aliases.md).

## Every value a source returns is stored against its entry

`source_value` holds one row per `(entry, source, kind, value)`, written on
every fetch of a non-gated entry whether the value resolves or not, with when
it was first and last seen.

Why:

- **Pending needs entries to point at.** The review page lists each value
  with the entries it was seen on and how many, and Map and New option tag
  exactly those entries the moment an alias exists. Without the rows, mapping
  a value would tag nothing until every entry was fetched again - a Replace
  of every type for each decision, at MAL's pace of one entry a second.
- **Pending is derived, not stored.** Because the raw values are kept,
  "pending" is just "resolves to nothing for this type" over the rows, so an
  alias edited anywhere - the review page, the option form, a Pull - changes
  what is pending with nothing to keep in step.
- **Values a source stops returning are kept.** A later fetch only bumps
  `last_seen_at`. A value it dropped is harmless: it tags nothing it did not
  tag before, and at worst lingers as pending until blocked. What does delete
  rows is settlement - once every value of an entry is mapped or blocked,
  Fill clears them; why is
  [2026-12-03-settled-source-values-are-cleared.md](2026-12-03-settled-source-values-are-cleared.md).

Rejected:

- **Log and skip, as IGDB did.** The log is per run and per machine; nothing
  could list what was skipped, how often, or on which entries, and mapping a
  value meant re-fetching to apply it.
- **A table of pending values only** (no per-entry rows). It could list a
  value but not tag its entries when mapped, and it would have to be kept in
  step with every alias write.
- **Deleting rows a later fetch did not return.** It would make a fetch
  destructive for no gain, and turn a source's flapping list into churn in
  the pending count.

## A tag added through an alias records the alias

`media_tag.alias_id` names the alias that put the tag there; `NULL` is a tag
no alias gave. It is kept through every rewrite of the field (`replace_tags`)
and through every save of the option (the option `PUT` diffs its alias rows
instead of deleting and re-inserting them), and becomes `NULL` when its alias
is deleted.

Why:

- **Blocking has to clean up, and only its own work.** A value blocked on a
  type must lose the tags it gave there, but an editor may have chosen the
  same option by hand on the same entry. Only a record of which alias added
  the tag tells the two apart, so a block never removes a hand-set tag.
- **It costs one nullable column** on a table every tag write already goes
  through.

Rejected:

- **Recomputing from the source values.** An entry that recorded `Fantasy`
  and holds `奇幻` might have been tagged by the alias or by hand; the rows
  cannot say which, so a cleanup by recomputation removes hand-set tags.
- **Removing nothing on a block.** Blocking would then only affect later
  fetches, leaving every tag the value had already given for an editor to
  find and remove one by one.
- **Removing every tag of the option on the blocked types.** It would remove
  the hand-set ones the block was never meant to touch.

What provenance does not survive is a Pull onto a database that never had
the tags: tags travel as values, so they arrive as hand-set. Carrying the
alias in the tag cells would change a cell format every entry tab and an
older sheet share, for a cleanup that only matters after a later block; the
cost was judged not worth it.
