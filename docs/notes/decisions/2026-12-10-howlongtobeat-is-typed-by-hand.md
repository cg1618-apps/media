# HowLongToBeat is typed by hand

A game's HowLongToBeat link and its three times (`hltb_main`,
`hltb_main_extra`, `hltb_completionist`) are typed by hand. No source fills
them, and Fill and Replace never touch them.

HowLongToBeat has no API. The app called the site's own search
endpoint, and the site now answers automated, non-browser clients with a
JavaScript "Client Challenge" page instead of results, so every lookup
failed: a production Replace Game failed on every media entry it asked
about.

Rejected:

- **Impersonating a browser to get past the challenge.** It deliberately
  evades a block the site put up, and it breaks again whenever the challenge
  changes.
- **Wikidata's HowLongToBeat ID (P2816), looked up by Steam appid or IGDB
  id.** Another source to maintain, it gives only the link and not the times,
  and its coverage is partial. Typing the link and the times together is
  simpler than fetching half of them.
- **Keeping the client behind `HLTB_ENABLED=false`.** Code that never runs is
  dead code, and it would still have to be maintained and tested.
