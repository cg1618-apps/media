# Metacritic link from Steam's answer

A game's Metacritic page link is filled automatically as a Reference Source
row. IGDB does not carry it (its `external_games` supplies the Steam appid,
not this).

- **The link comes from the Steam answer already fetched.** `appdetails`
  returns `metacritic.url` beside the score, so the link costs no request.
- **The redirect target is stored, not Steam's URL.** Steam's URL is a legacy
  form with a tracking tag that Metacritic redirects to `/game/<slug>/`.
  Rejected: storing Steam's URL verbatim.
