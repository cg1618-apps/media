# A source tags only an entry that holds no tag

A source writes tags to a media entry only when every tag field it writes is
empty - Genre Main, Genre Sub and Label on the mainstream types; Game Genre,
Game Theme, Game Mode, Game Platform and Label on a game. One tag in any of
them, and no source writes a tag to any of them, under Fill and every Replace
alike. The rule as it stands is
[systems/aliases.md](../../systems/aliases.md#tagging-fill-and-replace).

## Why

Tags are curated by hand once a source has seeded them. The owner removes
the tags a source got wrong and adds the ones it missed; an editor who has
touched the fields has decided what they hold. A Replace that adds every
resolved option beside what the fields hold undoes the removals on every
press of Save & Replace or Autofill, and nothing on screen says why the
removed tags came back. Only an entry with nothing at all has nothing to
lose, so that is the one entry a source tags.

The test is the whole entry, not one field. A hand-set Genre Main with an
empty Genre Sub is an editor's answer, not half of one; filling Genre Sub
from the source would mix the two again.

## A game's Label counts

A game's labels (3A, GOTY, indie) are hand-set rather than what IGDB returns,
but one is still the owner's hand on the entry, so it holds IGDB's tags back
like any other. Fill's eligibility (`needs_source_values`) reads the same
fields through the same helper (`holds_any_tag`): leaving the Label out
there would select a game holding only a Label on every Fill whose values
had settled, to ask IGDB for tags it would then not write.

## Rejected

- **Fill tags blank fields, Replace adds beside what is there.** The rule
  this replaces. Replace brought back every tag removed by hand.
- **Each field decides for itself.** A blank field beside a filled one would
  still take the source's tags - the same mixing, one field at a time.
- **Replace rewrites the fields with the source's answer.** It would delete
  every hand-set tag, which is worse than adding.
- **A per-entry "tags edited by hand" flag.** A second piece of state to
  keep in step with the fields, when the fields already say it.

The values are still recorded on every fetch, so a value no alias resolves
waits on the Alias Review page whether or not the entry took tags. The
review page's Map and New option are a decision rather than a fetch, and tag
the entries that recorded the value beside what they hold.
