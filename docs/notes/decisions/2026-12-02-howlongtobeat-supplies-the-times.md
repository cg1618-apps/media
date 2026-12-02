# HowLongToBeat supplies a game's three completion times

A game's and an h-game's `hltb_main`, `hltb_main_extra` and
`hltb_completionist` come from HowLongToBeat: from the one search result the
game is matched to, the same result its HowLongToBeat link is taken from.
IGDB is not asked for them. The present-tense rules - which field fills which
column, when Fill and Replace write them, what a stored link does to the
match - are in
[external-sources/howlongtobeat.md](../../external-sources/howlongtobeat.md).
This file holds why.

## Why HowLongToBeat and not IGDB

- **One source per figure.** The columns are named after HowLongToBeat and
  the entry already links to its HowLongToBeat page, so the figures should be
  the ones that page shows. Times from IGDB under that name were a second
  source for the same figures, and could disagree with the page the link
  opens.
- **IGDB's times cost a request of their own.** `game_time_to_beats` is a
  separate IGDB resource, so every IGDB fetch of a game spent a second
  request on it, and most games had no record there at all.
- **HowLongToBeat's answer is already in hand.** The search that finds the
  link returns `comp_main`, `comp_plus` and `comp_100` on every result row, so
  the three times cost no request beyond the search the link already makes.

## Why Replace overwrites them

The times are community averages that move as players submit, so they are a
figure to refresh, like a score, and not a fact to keep: Replace rewrites
them and Fill writes them only where empty. A 0 on the result is
HowLongToBeat's "no data", not zero hours, and is never written - a 0 written
over a real figure would destroy it.

## Rejected

- **Keep IGDB's times.** The second request per game, and figures that do not
  match the page the HowLongToBeat link opens.
- **Take both, IGDB's as a fallback where HowLongToBeat has none.** Two
  sources under one column name, with no record of which wrote a given value,
  and still the second IGDB request on every game.
