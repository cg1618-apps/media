# Metacritic from Steam, HowLongToBeat from the site's search, or nothing

A game's Metacritic and HowLongToBeat page links are filled automatically as
Reference Source rows. IGDB carries neither (its `external_games` supplies the
Steam appid, not these).

- **Metacritic comes from the Steam answer already fetched.** `appdetails`
  returns `metacritic.url` beside the score, so the link costs no request.
  Steam's URL is a legacy form with a tracking tag that Metacritic redirects to
  `/game/<slug>/`; the redirect target is what is stored. Rejected: storing
  Steam's URL verbatim.
- **HowLongToBeat comes from the site's own search, kept only when
  confident:** an exact match on a normalised name, aliases only when no name
  matches, the release year only to break a tie, and more than one survivor is
  no link. Rejected: a fuzzy "best" match, which puts plausible wrong links on
  the Sources card where nobody checks them; and a search-results URL, which
  links to a question rather than to the game.
- **The search is undocumented, so the client is written here rather than
  taken from a package.** It reads the endpoint's path out of the site's
  script and fetches a token the way the page does. Rejected: depending on
  `howlongtobeatpy`, which brings several runtime dependencies for three
  `requests` calls and randomises its User-Agent, which the token is bound to.
- **The search is a fetch, so it is not in post-processing.** Fill asks only
  for the entries it queues; post-processing runs on the event loop for every
  entry in the run.

Where the three time-to-beat figures come from is
[2026-12-02-howlongtobeat-supplies-the-times.md](2026-12-02-howlongtobeat-supplies-the-times.md);
how a search that found nothing is remembered is
[2026-12-02-a-howlongtobeat-miss-is-stored-on-the-entry.md](2026-12-02-a-howlongtobeat-miss-is-stored-on-the-entry.md).
