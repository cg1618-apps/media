# An alias may name All sources, and the source's own rows outrank it

An alias's source may be `all`: the row is read for a value whatever source
returned it. MAL and TMDB name most genres the same way (`Comedy`, `Drama`,
`Mystery`), and the reviewed vocabulary maps each such name to one option on
the same media types whichever source said it. Without All, every such
mapping is two or three rows that have to be kept in step by hand, and a
value added to one is quietly missing from the other. The rules as they
stand are [systems/aliases.md](../../systems/aliases.md#resolution).

## `all` is a value of the `source` column

`system_option_alias.source` stays `NOT NULL`, and `all` is one more value of
it (`ALL_SOURCE`, in `ALIAS_ROW_SOURCES`). Resolution reads the rows of the
value's source and of `all` in one query on the existing
`ix_system_option_alias_lookup`. The unique indexes need no change: All counts
as a source of its own, so one option may hold `Action` for `all` and for
`mal`, two `all` rows of one value on one option still collide, and one value
has at most one All block. No schema migration was needed.

Rejected:

- **A `NULL` source meaning any.** `NULL`s never collide in a unique index,
  so `uq_system_option_alias_normalised` would stop holding for exactly the
  new rows, and every lookup would need an `OR source IS NULL` the lookup
  index cannot serve as one range.
- **A separate table of source-free aliases.** Two tables answering one
  question - what does this value become - doubles every reader (resolution,
  the review page, the listing, Backup and Pull) for no rule the column
  cannot carry.
- **Expanding All into one row per source on save.** It keeps the old
  resolver, but the rows drift apart as soon as one is edited, which is the
  problem All exists to remove, and a fourth source would need every All
  alias rewritten.

## The source's own rows outrank All, per value and media type

For a value and a media entry's type, when any row of the value's own source
covers the type - mapped or a block - those rows are the whole answer, and the
All rows are not read. Only where the source has none do the All rows apply.
So a source-specific alias or block is an exception carved out of an All
rule, the ordinary most-specific-match-wins shape.

Rejected:

- **The union of the source's rows and All's.** A source-specific alias could
  then never replace an All mapping, only add to it, and a source-specific
  block against an All alias would need a rule of its own for which wins.
- **Precedence per category rather than per value and type.** It would let an
  IGDB alias in Game Theme and an All alias in Label both apply to one game,
  which reads as more permissive, but it makes the answer depend on which
  categories the rows happen to sit in. Per value and type, one glance at the
  source's rows says whether All is in play.

## Each category takes its own sources and media types

Genre Main and Genre Sub take All, MAL and TMDB and every ungated type but
game; Label takes All and all three sources and every ungated type; the four
game categories take IGDB alone and game alone. The types are derived from
the tag fields (`alias_media_types`), not listed, so a category's types follow
the fields it is on. IGDB is kept out of Genre Main and Genre Sub because no
type IGDB fills has those fields: the row could never resolve. MAL and TMDB
are kept out of the game categories for the same reason, and All with them:
only IGDB fills a game, so an All row there would be an IGDB row under a
second name. The option
form and the review page's actions both ask `alias_rule_errors`, so the two
ways of writing an alias cannot disagree.
