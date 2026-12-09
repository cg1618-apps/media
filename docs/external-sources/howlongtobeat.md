# HowLongToBeat

Last verified: 2026-12-09

What Fill and Replace write, and when: [D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type).

HowLongToBeat supplies four things on a game and an h-game, all off the one
search result the game is matched to:

- the **link to the game's page**, `https://howlongtobeat.com/game/<id>`, as
  the `HowLongToBeat` reference `media_source` row;
- the three **completion times**, in hours: `hltb_main` (main story),
  `hltb_main_extra` (main + extras) and `hltb_completionist`.

IGDB supplies none of them. It has no HowLongToBeat link (neither its
`external_game_sources` nor its `website_types` include HowLongToBeat or
Metacritic), and its own time-to-beat resource is not asked: one source per
figure, and HowLongToBeat's search result already carries the times - see
[2026-12-02-howlongtobeat-supplies-the-times.md](../notes/decisions/2026-12-02-howlongtobeat-supplies-the-times.md).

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
   `game_name`, `game_alias` (comma-separated), `release_world` (a year) and
   the three averages `comp_main`, `comp_plus` and `comp_100`, in **seconds**.

| Concern | Behaviour |
|---|---|
| Throttle | None published. Every request — discovery, token and search — waits until `MIN_INTERVAL` (1 s) after the previous one. A lookup is one search once the endpoint and token are cached; the first in a process also reads the home page, its scripts up to the one carrying the search, and the token. |
| Timeout | `TIMEOUT` (15 s) on every request. |
| Failure | A search that cannot be made raises `HLTBUnavailable` out of `search_hltb`, carrying a short reason: `unreachable` (a network error or timeout), `no token` or `no token (<status>)` (the token request failed), `rate limited (429)`, `search answered <status>` (any other non-200; a 403 or 404 also drops the cached path and token), or `unreadable answer` (a body that is not JSON, or JSON whose `data` is not a list). `autofill_hltb_source` reports it on the entry as `HowLongToBeat: fetch failed (<reason>)` - see [A failed fetch](README.md#a-failed-fetch) - writes nothing and stamps no miss. Not retried with backoff: the next Fill or Replace asks again. |
| A miss | A search that answers but has no result that is this game is **not** a failure: nothing is reported, and the entry's `hltb_missed_at` is stamped (below). |
| Off switch | `HLTB_ENABLED=false` (`settings.hltb_enabled`) sends nothing at all: `search_hltb` answers `None` without asking, and `autofill_hltb_source` returns before it, so nothing is written, reported or stamped. The test suite sets it in `tests/conftest.py`, so no test that runs the game pipeline searches the live site. |

## Which result is the game

`find_hltb_game(term, names, year, game_id=None)` (`hltb.py`) makes the one
search and returns the matched result row itself, or `None`. Which row
depends on whether the entry already has a HowLongToBeat link.

### An entry with no link — `pick_hltb_game`

A wrong link is worse than no link, so only one confident candidate is kept
(`app/utils/hltb_utils.py`):

- **The term** is the game's first Latin name — English, else romanised, else
  the first alt fragment — since the site's search is English
  (`hltb_search_names` in `autofill.py`). A game with no Latin name is never
  searched. **Every** name, Japanese included, takes part in the match.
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
- **One `game_id` left is the answer**, and its first result row is returned,
  because the times are read off it. None, or several, is `None`: a miss.

Checked against the live site: `The Witcher 3: Wild Hunt` (2015) → `10270`;
`Doom` with no year → none, since 1993's and 2016's are both exact; `Doom`
with 2016 → one game; an invented title → none.

### An entry that has a link — `hltb_result_for_id`

An entry whose HowLongToBeat row is already stored - fetched, or typed by
hand - is searched by its name all the same, because the times live only on a
search result; there is no per-game request. The link says which game it is,
so the name rule is not asked: `hltb_game_id_from_link` reads the id out of
the stored URL (`howlongtobeat.com/game/<digits>`), and the result whose
`game_id` equals it is taken.

- **No result has that id** (the name search does not surface the linked
  game): everything stored is kept. It is neither a failure nor a miss -
  nothing is reported and `hltb_missed_at` is not stamped, since the link
  itself is not in doubt.
- **A stored row whose URL carries no game id** (a search page, another
  site): the entry is not searched at all, because there is nothing to match
  a result against and the name rule must not override a hand-entered row.

## What is written — `autofill_hltb_source`

`autofill_hltb_source(game, db, *, overwrite=True)`
(`app/services/domain/autofill.py`) works on a `Game` or an `HGame` - both
carry the en / roman / alt / jp names, a `release_date` and the `hltb_*`
columns. It does not commit and never raises. On a match:

| Result field | Written to | Rule |
|---|---|---|
| `game_id` | the `HowLongToBeat` reference `media_source` row, `https://howlongtobeat.com/game/<game_id>` (`hltb_link_for`) | **Fill-only** (`upsert_main_source`), on Fill and Replace alike: written only when the entry has no such row, so a hand-entered row wins. |
| `comp_main` | `hltb_main` | Seconds ÷ 3600, rounded to one decimal (`hltb_utils.hltb_times`). **Overwritten by Replace**, written only where empty by Fill. |
| `comp_plus` | `hltb_main_extra` | As `hltb_main`. |
| `comp_100` | `hltb_completionist` | As `hltb_main`. |
| — | `hltb_missed_at` | Cleared (`NULL`) on any match. |

**A 0 is HowLongToBeat's "no data", not zero hours.** `hltb_times` reads 0, a
missing field and an unreadable value alike as `None`, and a `None` is never
written - not even by Replace - so a figure already on the entry survives a
result that has none.

`overwrite` is `True` for every Replace - the bulk Replace, the detail page's
**Autofill & update**, the Add page's save and Modify's **Save & Replace**
(all through `apply_single_replace_game` / `_h_game`) - and `False` for Fill
(`_fill_game` / `_fill_h_game`). The function returns `True` only when it
added the link row.

## When it runs, and how often it asks

- **Replace** — `apply_single_replace_game` / `_h_game`, so a bulk Replace
  and the single-entry Replace (the entry's Autofill button, which the Add
  page and Modify's Save & Replace also call after a save) — searches every
  game with a Latin name, whatever it already holds, a stamped miss included
  - except one whose stored row carries no game id (above).
  A save on its own fetches nothing. Both run the fetch in the threadpool
  (`run_in_threadpool` in `run_replace_single` and `run_replace`), never on
  the event loop.
- **Fill** searches queued entries only, inside `_fill_game` /
  `_fill_h_game`, and not in post-processing as SteamDB is: it is a fetch,
  and post-processing runs on the event loop for every entry in the run.
  `has_missing_values_hltb(db, entry)` (`app/services/domain/checking.py`) is
  a clause of both game's and h-game's `fill_eligible`: it admits an entry
  whose HowLongToBeat row **or** any of the three times is empty, that has a
  Latin name, and whose `hltb_missed_at` is `NULL`. `autofill_hltb_source`
  with `overwrite=False` checks the same conditions, and also skips an entry
  whose row and three times are all present, so an entry queued for another
  source's sake costs no search.
- **A miss is stored on the entry.** `hltb_missed_at` (a nullable naive
  Taipei timestamp on `games` and `h_game`) is set to `get_taipei_now()` when
  the name search finds no match for an entry with no link, and cleared on any
  match. Fill skips a stamped entry; the bulk Replace, the Autofill button and
  Save & Replace always ask, so a game HowLongToBeat lists later, or whose name
  is corrected, picks its link and times up there. The stamp travels in Backup
  and Pull, so a machine that pulled does not repeat the other's misses. It is
  not in the API schemas and is not shown on any page. Why it is a column:
  [2026-12-02-a-howlongtobeat-miss-is-stored-on-the-entry.md](../notes/decisions/2026-12-02-a-howlongtobeat-miss-is-stored-on-the-entry.md).
- **A game HowLongToBeat has no time for stays eligible.** A 0 is never
  written, so a game whose result has no completionist time keeps
  `hltb_completionist` empty, is admitted by
  `has_missing_values_hltb` on every Fill, and is searched each time - one
  request per Fill. Accepted, as for the other sources that never complete an
  entry ([open-items.md](../open-items.md)).
