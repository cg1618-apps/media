# Anime remake is a yes / no flag

`anime.is_remake` is a boolean: Remake when true, Not remake when false. It
was a text column over `Original` / `Remake`.

- **The word "original" means something else for anime.** An original anime
  is one with no adaptation source - not based on a manga, a novel or a game.
  Labelling every non-remake "Original" put that meaning on adaptations too,
  so the field never offers the word: the form's checkbox, the detail page,
  the library filter (`Not remake`, `Remake`) and the completeness label all
  say Remake.
- **Yes / no is all the field ever said.** Two values, one of them the
  default, is a flag, and a vocabulary of two added a fixed-choice entry, a
  `/api/constants` key and an off-list case for nothing.
- **Its own column, not `is_main`.** Anime's `is_main` already answers
  本傳 / 外傳 / 前傳 / 後傳, so folding Remake into it would mix two
  questions; `originality` already means 原版 / 同人 on the gated types.
- **Never empty, `false` by default.** An anime that says nothing is not a
  remake, so a write of null is a 422 rather than a silent `false`.
- **Part of the duplicate key, and not auto-filled.** A remake usually shares
  the name of the anime it remakes, so the flag keeps the two out of one
  duplicate cluster; and a remake is usually filled from that anime, so
  auto-fill copying the flag would mark the wrong one.
- **No tie to the `remake` relation kind.** The media relation kinds Remake /
  Original name a link between two media entries; this flag is a property of
  one, and nothing derives either from the other.

Rejected: keeping the text column and renaming its first value (`Not
remake`) - still a two-value vocabulary standing in for a boolean.
