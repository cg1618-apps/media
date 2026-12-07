# Calculate All seeds sequel chains, once per franchise

- **Relations stay hand-curated.** An automatic prequel/sequel derivation was
  retired because it guessed wrong; this does not bring it back. It is a
  one-time seed (`seed_sequel_relations`) of the one chain that is rarely
  wrong — seasons of one show in one series, ordered by `season_part` — so a
  newly imported franchise does not start with an empty canvas.
- **Anime, TV Shows and Cartoons, in franchises typed Anime, TV or Cartoon.**
  The three types number their seasons the same way, so the chain is as
  reliable for a TV Show or a Cartoon of airing type TV as for a TV / ONA
  anime. A Cartoon with no airing type is left out: nothing says it is a
  season rather than a film or a special. Seeding only anime was rejected
  because it left every live-action and cartoon franchise to be chained by
  hand for no reason the rule itself supplied.
- **Grouped by media type as well as series.** An anime and a TV Show in one
  series are two adaptations, not two seasons, and their season numbers
  count different things; chaining across types would invent a Sequel.
- **Gated on the franchise having no relations at all.** One row touching any
  media entry of the franchise, of any type, at either end, means somebody
  has started curating it, and the seed writes nothing there. It never adds a
  link beside a hand-made one, and deleting a seeded row is never undone.
  Seeding the missing links of a curated franchise was rejected for the same
  reason: a row the owner deleted would come back. The check Sequels Not
  Linked lists those pairs instead, and the owner decides.
- **A franchise is seeded once.** Its own rows close the gate; idempotence
  comes from the gate, not from a marker column, and seeded rows are ordinary
  rows.
- **Ties are skipped, not guessed.** Two media entries with the same
  `(season, part)` key leave the whole group unwritten and are counted in the
  message. A wrong stored relation is worse than a missing one.
- **One sort key**, `season_part_sort_key`, shared with the `ep_previous`
  derivation, so the two never disagree about which season comes first.
