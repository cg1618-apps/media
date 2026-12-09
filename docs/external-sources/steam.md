# Steam

Last verified: 2026-12-09

Steam fills the columns IGDB cannot: list prices, the Metacritic critic score,
the achievement total, and — for this collection specifically — hours played
and achievements earned. It never writes `steam_appid` or `steam_link`
itself; those are IGDB's job (see [IGDB](igdb.md) and the mapping table there) —
Steam only ever *reads* the appid IGDB (or a hand-typed link) already put on
the row. Getting this backwards was a real bug in an early draft of this
integration.

**`autofill_game_from_steam` writes no cover**, on either table. Steam's cover
comes through two separate functions, `autofill_cover_from_steam` (the
portrait capsule) and `autofill_cover_from_steam_header` (the landscape header
image), which both tables' Fill and Replace and the Calculate page's
missing-cover tool call, and which do nothing while the entry already has a
cover - an upload included, which is never replaced. The order is what
differs: a game calls it after IGDB, so the capsule is only the fallback for a
game IGDB has no cover for, or one linked to Steam alone; an h-game calls it
before IGDB's cover (see [DLsite](dlsite.md)). It asks
`fetch_steam_library_capsule_url(appid)` for the portrait library capsule on
Steam's image CDN -
`https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/<appid>/library_600x900_2x.jpg`,
then `library_600x900.jpg` - probing each with a `HEAD` and downloading the
first that answers 200. The CDN is not the storefront, so the probe neither
spends nor waits on the storefront window. Both answering 404 means no
capsule: an app whose store assets live at a hashed path has none at the
unhashed one.

That is what the header image is for. `autofill_cover_from_steam_header` runs
last in both cover chains - after the capsule on a game, after IGDB's cover on
an h-game - and only while the entry still has no cover, including when the
capsule existed but its download failed. It asks the storefront for
`appdetails?cc=us` and reads `header_image` out of the data block
(`steam_header_image_url` in `app/utils/steam_utils.py`). That URL is handed
over rather than built, so it names the hashed path a newer app uses: every
app has one. It is the 460x215 landscape capsule, which is why every portrait
source comes first. The lookup is one more storefront request, spent only on
an entry still coverless at that point, and it is throttled like any other.
An app the storefront has no record of, or a storefront that could not be
asked, is not reported again by the header lookup: `autofill_game_from_steam`
asked the storefront for the same app first and already reported it. A single
action that found the storefront window spent skips the header lookup
altogether (see [Throttling](#throttling)); the capsule, on the image CDN, is
still tried.

## Two hosts, two auth stories

| Host | Auth | Used for |
|---|---|---|
| `store.steampowered.com/api/appdetails` | **none** | prices, the Metacritic score, the achievement total |
| `api.steampowered.com` | `settings.steam_api_key` (`STEAM_API_KEY`) + `settings.steam_id` (`STEAM_ID`) | playtime, achievements earned |

This split is deliberate and gives graceful degradation: **the storefront
half needs no configuration whatsoever.** A missing key, a missing steamid, or
a private profile skips only the progress half (`hours_played`,
`achievements_earned`); an app the account does not own skips
`achievements_earned` silently (see
[An app the account does not own](#an-app-the-account-does-not-own)); prices,
the Metacritic score and the achievement total keep filling normally. The
skip is not silent: when the progress would be read and either credential is
missing, the entry is reported as `Steam: fetch failed (Web API credentials
not set)` (see [Failures](#failures)), and no Web API request is made.
The progress columns stay `null` until both variables are set, which is a
per-machine `.env` matter and not a property of the code — do not read a
`null` `hours_played` as a bug before checking them.

**`STEAM_ID` must be the 64-bit form**: 17 digits beginning `7656119`, the
number in a `/profiles/` URL. The vanity name from an `/id/` URL and the
display name both look plausible and are both rejected. Steam answers `400`,
which `_web_request` catches and names rather than retrying — "STEAM_ID is
probably not a 64-bit steamid" in the log is that case, and it is the one
Steam misconfiguration that produces no other symptom, since the storefront
half carries on filling perfectly.

## An app the account does not own

`GetPlayerAchievements` answers **403 `{"error": "Profile is not public"}`**
for any app the account does not own — with a public profile, public game
details and a valid key. The message is Steam's and it is wrong: the same
account gets `200` for an owned app and `400 "Requested app has no stats"`
for an owned app that publishes no achievement schema, so a 403 on this
endpoint means *unowned*, not *private*.

A tracked game need not be a Steam-owned one — it may be played on a console,
or simply wanted — so this is an ordinary outcome and not a fault.
`fetch_player_achievements` therefore answers it from the cached library
instead of over the wire: an appid `fetch_owned_games()` does not list
returns `None` with no request made, which costs nothing and produces no
warning. **An unreachable library is not an empty one** — when
`fetch_owned_games()` itself returns `None` (no credentials, a genuinely
private profile, a failed call), ownership is unknown and the request is
still made.

That leaves a 403 reachable only when the library call failed too, so the
warning names both possibilities rather than asserting privacy. A `401` is
the key alone and says so.

## Turning Steam off entirely

`STEAM_ENABLED=false` (`settings.steam_enabled`, default `true`) makes both
halves a no-op: `_store_request` and `_web_request` return `None` before
`requests.get`, so no connection is attempted at all. `autofill_game_from_steam`
also returns at once when the switch is off, before asking anything, so a
machine with Steam switched off is not reported as failing: a Fill or Replace
completes, leaves the Steam columns alone and says nothing about Steam. The
header-image cover lookup gets the storefront's `None` and writes nothing.

The guard sits in the two request helpers as well as in the autofill so that
no future call site can route around it. Note that this is the only switch
that stops the storefront half — `STEAM_API_KEY` / `STEAM_ID` gate the Web
API alone, and `store.steampowered.com` needs neither.

Why it exists: Steam is the one integration whose hosts sit behind TLS
interception on some corporate networks. There, the `key=` and `steamid=`
parameters of the Web API travel in a URL the proxy can read and log, and even
a *refused* connection is still a logged connection. The switch is per-machine
via `.env`, like the credentials themselves — see
[switching-environments.md](../switching-environments.md).

## Which record in the answer is the app's

`appdetails?appids=N` answers an object of records, each `{"success": …,
"data": {…}}`, but **the key a record is filed under is not reliably `N`**.
The storefront files it under another number: `appids=620` answers under
`"323180"`, `appids=1245620` under `"2855530"`, `appids=4090260` under
`"5009630"`. The data block still names the app it describes, in
`data.steam_appid`.

So `fetch_steam_appdetails` does not index the answer by the appid it asked
for. `_appdetails_entry` takes, in order: the record under `str(appid)` when
there is one; the record whose `data.steam_appid` equals the appid; and the
answer's only record, but only when it says `success: true` - a failed record
has no data to identify it by. An answer with several records and none naming
the app yields `None` rather than a guess, which would file one game's
prices on another, and logs a warning. A `success: false` record, wherever it
is filed, raises `RecordNotFound` - the app is delisted or region-locked in
that region - as a 404 from the storefront does, so the autofill can tell "no
record here" from "the storefront could not be asked" (`None`).

## Requests per game

`appdetails` returns `metacritic`, `achievements` and `price_overview` in one
response, so the non-price payload rides along with the `cc=us` call and the
other two regions are fetched for their prices alone — three storefront calls
per game, not four:

| Call | Count |
|---|---|
| `appdetails?cc=us` | 1 (prices + Metacritic + achievement total) |
| `appdetails?cc=jp`, `cc=tw` | 2 (prices only) |
| `GetPlayerAchievements` | 1, only when credentials are set |
| `GetOwnedGames` | **once per run**, not per game |

`GetOwnedGames` returns the whole library's `playtime_forever` in a single
response, so `app/services/pipelines/specs.py` fetches and caches it once at
the start of a Fill or Replace run (`_start_game_run`, wired as `pre_run` on
the game spec) rather than once per entry — playtime therefore costs nothing
extra per game. A run that outlives the in-memory cache's `OWNED_CACHE_TTL`
(300 s) pays one more library request and gets fresher data in exchange.

## Throttling

The storefront's ceiling is ~200 requests per 5 minutes per IP — observed,
not published, so `SteamStoreRateLimiter` (the shape of `IGDBRateLimiter`) is
deliberately conservative. At three calls per game that is ~66 games per 5
minutes, so **Steam, not IGDB, sets the pace of Fill Game and Replace Game.**
`STEAM_PAUSE = 0.5` seconds in `specs.py` is polite spacing on top of the
limiter, not the guard itself; the guard is the `budget` hook
(`steam_store_rate_limiter.has_capacity`), which stops a run cleanly and
names the remainder once the window is spent — the same bargain Comic Vine
makes with its hourly quota — and the log row is `Partial`. The limiter never
sleeps on a spent window: `wait_if_needed` raises `LimitUsedUp` for a request
that does not fit, and `autofill_game_from_steam` records it as the warning
`Steam: storefront limit used up; skipped` (the header-image lookup stays
silent, as Steam's autofill already reported it).

`has_capacity(requests=1)` answers whether that many more storefront requests
fit in every window without waiting. The bulk run calls it with the default
of one, between entries. **A single action** - the detail page's Autofill
button, the Add page's save, Modify's Save & Replace - asks
`_steam_store_open` (`app/services/domain/post_processing.py`) before the
Steam step, which calls `has_capacity(len(REGIONS) + 1)`: room for a whole
game's storefront requests - one per region, plus the header-image fallback. When there is none, the single action does
not wait on the window, which could take minutes inside an admin's request:
it skips `autofill_game_from_steam` and the header-image lookup, saves the
entry with whatever IGDB and HowLongToBeat wrote, and records the warning
`Steam: storefront limit reached; try again later`, which the answer carries
as a yellow toast. The library capsule is on the image CDN, not the
storefront, so it is still tried. An entry with no appid skips the check.

## The SteamDB link is derived, not fetched

A game's SteamDB page is `https://steamdb.info/app/<steam_appid>/` — the same
appid the store URL carries — so nothing is requested to produce it.
`derive_steamdb_source` writes it as a `media_source` reference row. In
Replace it runs **before** the fetch below, so a storefront that is down or
out of budget does not cost the entry its link; in Fill it runs as
post-processing, over every entry rather than only the queued ones. It is
fill-only: a hand-entered SteamDB row is left alone. See
[D1](../business-logic/D1-logic-that-does-work.md#steamdb-link-from-the-steam-appid).

## The Metacritic link rides on the same answer

`appdetails` carries `metacritic.url` beside the score, so the link costs no
request of its own. Steam answers Metacritic's legacy per-platform form with a
tracking query — `https://www.metacritic.com/game/pc/elden-ring?ftag=MCD-06-10aaa1f`
— and Metacritic answers that with a 301 to `https://www.metacritic.com/game/elden-ring/`,
one page per game. `metacritic_link_for` (`app/utils/steam_utils.py`) stores the
page it redirects to: the query and fragment dropped, a known platform segment
(`METACRITIC_LEGACY_PLATFORMS`) removed, the host made `www.metacritic.com`. A
Metacritic path of any other shape keeps its path; another host is no link.
`autofill_game_from_steam` writes it as the `Metacritic` reference row, on a
game and an h-game alike — an h-game has no score column, but the page is still
the game's. Fill-only, through `upsert_main_source`: a hand-entered Metacritic
row is left alone. A game Steam has no Metacritic block for gets no row. See
[D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type).

## Mapping — `map_steam_to_game_data`

Columns, plus the Metacritic link above. Steam writes no tag and no credit, so
it never touches the alias layer. `header_image` is not mapped here: it is a cover source, read by
`steam_header_image_url` for `autofill_cover_from_steam_header`.

| Steam field | Column | Rule | Note |
|---|---|---|---|
| `metacritic.score` | `metacritic_score` | overwrite by Replace; Fill writes it only when empty | 0-100 int |
| `metacritic.url` (as `metacritic_url`, via `metacritic_link_for`) | the `Metacritic` reference `media_source` row | fill-only (`upsert_main_source`) | canonical `/game/<slug>/`; also written on an h-game |
| — | `metacritic_user_score` | never | not published by Steam; stays hand-typed |
| `price_overview.initial` | `price_original_{us,jp,tw}` | fill-only | list price, not the launch price |
| `price_overview.final` | nothing | never | the number a sale moves; stale as soon as the sale ends, so it is not kept |
| `achievements.total` | `achievements_total` | fill-only | absent for many games |
| `playtime_forever` (from `GetOwnedGames`, minutes ÷ 60) | `hours_played` | overwrite by Replace, only when empty by Fill; guarded | see below |
| unlocked count (from `GetPlayerAchievements`) | `achievements_earned` | overwrite by Replace, only when empty by Fill; guarded | see below; not requested at all for an app the library does not list |
| `name`, `short_description` | nothing | never | name is identity; no summary column, as with IGDB |
| `genres`, `categories` | nothing | never | IGDB already owns the game vocabulary |

**Currency.** Steam returns every price as an integer with two implied
decimals, regardless of currency — yen included, despite yen having no minor
unit in the real world. `PRICE_SCALE = 100` in `app/utils/steam_utils.py`
divides uniformly. Verified against the live storefront with
app 1245620: USD `5999` → $59.99, JPY `902000` → ¥9,020, TWD `179000` →
NT$1,790. `map_steam_to_game_data` also asserts the returned `currency`
matches what the requested `cc` should answer in (USD / JPY / TWD) and drops
that region's prices with a warning on a mismatch, so a silent region
redirect can never write a US price into `price_original_jp`.

**Replace overwrites, Fill fills.** `autofill_game_from_steam(game, db, *,
overwrite=True)` writes the Metacritic score and the two progress columns
over what is stored when `overwrite` is `True` - every Replace: the bulk
Replace, the Autofill button, the Add page's save and Save & Replace - and
only into an empty column when it is `False`, which Fill passes. The list
prices and the achievement total are written only where empty by every
caller (`STEAM_FILL_ONLY_COLUMNS`), and a `None` from Steam never writes
(`_steam_write`). With `overwrite=False` and every progress column the
table has already filled, the Web API is not asked at all.

**Absent prices are normal.** A free or unreleased game has no
`price_overview` at all; the price columns stay `null` and `is_free` is
recorded in the mapped data, so a null price reads as explainable rather than
broken.

## The two progress guards

Every write to `hours_played` / `achievements_earned` passes both, in order,
inside `autofill_game_from_steam`:

1. `steam_progress_sync is False` → skip both columns entirely. `None` does
   **not** block — it means "never asked" and counts as permission. This one
   is a boolean, not a completion axis: it says whether Steam may write, not
   what happened in the game, so it has no use for an `Inapplicable`.
2. A value that is `0` or unknown (`None`) → skip that column. A game owned
   but never launched on Steam reports `playtime_forever = 0`, and without
   this guard the first run would erase a hand-typed figure before anyone had
   reason to set the lock.

`steam_progress_sync` exists for the game owned on Steam but played
elsewhere — 200 hours on PS5, 2 on Steam — where without the lock a Replace
run would overwrite 200 with 2.

## Failures

Each is reported on the entry with `fetch_failed` (the message is
`Steam: fetch failed (<reason>)`) - a single action answers it as a yellow
toast, a run counts the entry failed - see
[A failed fetch](README.md#a-failed-fetch). Steam switched off
(`STEAM_ENABLED=false`) reports nothing, and neither does an entry with no
appid.

| What happened | Reason reported |
|---|---|
| No region has a storefront record of the app: every one of `us`, `jp`, `tw` answered 404 or `success: false` (`RecordNotFound`) | `no such record` |
| No region answered with a record, and at least one could not be asked (`None`) | `unavailable` |
| The storefront retries were spent (`RetryError`) | `unavailable` |
| The progress would be read - `steam_progress_sync` is not `False`, and the run is a Replace or a progress column the table has is empty - but `STEAM_API_KEY` or `STEAM_ID` is not set (`web_api_configured()`) | `Web API credentials not set` |
| Both credentials are set, but the owned-games library could not be read (`fetch_owned_games()` answered `None`: a refused key, a private profile, a failed call) | `library unavailable` |
| Anything else that raised | the exception's message |

One region without a record while another answers is ordinary - an app
region-locked out of one store - and is not reported; the prices of the
regions that answered are written. An app the library does not list is
ordinary too: `achievements_earned` is skipped without a request, as
[above](#an-app-the-account-does-not-own). After `library unavailable` the
playtime is not written, and the achievement request is still made, because
ownership is unknown.

## Eligibility and Replace

`has_missing_values_game_steam` (`app/services/domain/checking.py`) is
deliberately **not** folded into `GAME_FIELDS_TO_FILL`: a free game has no
price, an obscure one no Metacritic score, and many have no achievements, so
testing those columns individually would leave such an entry eligible
forever. It instead asks whether the entry has an appid and Steam has written
**nothing at all** yet — `steam_appid is not None and metacritic_score is
None and price_original_us is None and achievements_total is None` — which
bounds the retry to the genuinely empty case. Game's `fill_eligible` is an OR
of this, IGDB's own missing-values check, the IGDB slug lookup
(`needs_igdb_id_lookup`) and HowLongToBeat's (`has_missing_values_hltb`), but
the sources are not independent in practice: `_fill_game` always calls every
autofill, and `autofill_game_from_igdb` only skips on a missing `igdb_id`, not
on already-complete columns. So an entry admitted *solely* by the Steam clause
(IGDB columns already full) still spends `autofill_game_from_igdb`'s one IGDB
request before Steam's three run. Fill calls `autofill_game_from_steam` with
`overwrite=False`, so it never rewrites a score or progress figure already
stored.

Refreshing what is already there is Replace's job: **game's Replace**,
`replace_select = _linked(Game, Game.steam_appid, Game.steam_link,
Game.igdb_id, Game.igdb_link)`, runs `autofill_game_from_igdb` (fill-only,
so it only fills gaps) and then `autofill_game_from_steam` with
`overwrite=True`, which overwrites the Metacritic score and the two progress
columns; the list prices and the achievement total stay fill-only.
