# HowLongToBeat

Last verified: 2026-12-01

HowLongToBeat supplies one thing: the **link to a game's page**,
`https://howlongtobeat.com/game/<id>`, as the `HowLongToBeat` reference
`media_source` row on a game or an h-game. Its time-to-beat figures are not
read — the three `hltb_*` columns come from [IGDB](igdb.md#time-to-beat). IGDB cannot
supply the link either: neither its `external_game_sources` nor its
`website_types` include HowLongToBeat or Metacritic.

**HowLongToBeat publishes no API.** `app/services/integrations/hltb.py` calls
the endpoint the site's own search box posts to, and the site moves that
endpoint and changes its authentication from time to time — so this
integration can stop working without any change here. The client takes the
same three steps as the maintained `howlongtobeatpy` package, without its
dependencies (`aiohttp`, `fake_useragent`, `beautifulsoup4`):

1. **Find the endpoint.** `GET https://howlongtobeat.com/`, then each
   `/_next/static/chunks/*.js` script the page loads, until one contains a
   `fetch("/api/...", {method: "POST"})`. Today that is `/api/search/site`,
   which is also `FALLBACK_SEARCH_PATH`, tried when no script names one. The
   path is cached for the life of the process; a 404 from it drops the cache
   and discovers again, once.
2. **Get a token.** `GET <endpoint>/init?t=<epoch ms>` answers
   `{"token": "..."}`, sent back as the `x-auth-token` header. The token is
   bound to the caller's address and User-Agent, so one fixed browser
   User-Agent is sent on every request. It is cached until a search answers
   403, which fetches a fresh one and retries, once — what the site's own
   script does.
3. **Search.** `POST <endpoint>` with the site's JSON search body
   (`searchType: "games"`, `searchTerms` the term split on spaces, 20 results).
   The answer's `data` is the result list; each row carries `game_id`,
   `game_name`, `game_alias` (comma-separated) and `release_world` (a year).

| Concern | Behaviour |
|---|---|
| Throttle | None published. Every request — discovery, token and search — waits until `MIN_INTERVAL` (1 s) after the previous one. A lookup is one search once the endpoint and token are cached; the first in a process also reads the home page, its scripts up to the one carrying the search, and the token. |
| Timeout | `TIMEOUT` (15 s) on every request. |
| Failure | Never raised. A network error, a 429, any other non-200, a body that is not JSON or an endpoint that cannot be found is logged as a warning and answered `None`; the entry gets no row and the run goes on. Not retried with backoff: a miss is retried by the next bulk Replace or Autofill instead. |
| Off switch | `HLTB_ENABLED=false` (`settings.hltb_enabled`) sends nothing at all. The test suite sets it in `tests/conftest.py`, so no test that runs the game pipeline searches the live site. |

## Matching — `pick_hltb_game_id`

A wrong link is worse than no link, so only one confident candidate is kept
(`app/utils/hltb_utils.py`):

- **The term** is the game's first Latin name — English, else romanised, else
  the first alt fragment — since the site's search is English. A game with
  none is not looked up. **Every** name, Japanese included, takes part in the
  match.
- **Names are compared on `hltb_match_key`**: `normalize_name`'s width, case
  and whitespace folding, with punctuation and `™ ® ©` dropped too, so
  `The Witcher 3: Wild Hunt` and `the witcher 3 - wild hunt` are one title.
  The match is exact: `The Witcher 3` matches neither the base game nor
  *Hearts of Stone*.
- **A result's own `game_name` first.** Only when no result's name matches is
  `game_alias` consulted, so an edition that lists our title as an alias
  cannot make an exact name ambiguous.
- **The release year breaks ties, and only ties.** Several matches and a known
  year keep those whose `release_world` is that year. A lone exact match is
  kept even when its year differs, because a JP release and a worldwide one
  often sit a year apart.
- **One `game_id` left is the answer.** None, or several, is no row.

Checked against the live site: `The Witcher 3: Wild Hunt` (2015) → `10270`;
`Doom` with no year → none, since 1993's and 2016's are both exact; `Doom`
with 2016 → one game; an invented title → none.

## When it runs, and how often it asks

`autofill_hltb_source` (`app/services/domain/autofill.py`) wraps the lookup,
and costs no request for a game that already has the row, fetched or typed by
hand — which is also what makes the row fill-only.

- **Replace** — `apply_single_replace_game` / `_h_game`, so a bulk Replace
  and the single-entry Replace (the entry's Autofill button, which the Add
  page and Modify's Save & Replace also call after a save) — looks up any
  game without the row, a remembered miss included. A save fetches nothing.
  Both run the fetch in the threadpool (`run_in_threadpool` in
  `run_replace_single` and `run_replace`), never on the event loop.
- **Fill** looks up queued entries only, inside `_fill_game` / `_fill_h_game`,
  and not in post-processing as SteamDB is: it is a fetch, and post-processing
  runs on the event loop for every entry in the run. A game Fill does not queue
  gets its link from the next Replace or Autofill.
- **A miss is remembered** for the life of the process (`_hltb_misses`, keyed
  by `system_id`). Fill does not ask again for a remembered miss; a bulk
  Replace and the single-entry Replace do, so a game HowLongToBeat lists later, or
  whose name is corrected, picks its link up on the next Replace or Autofill.
  A restart forgets every miss.
