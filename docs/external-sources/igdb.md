# IGDB

Last verified: 2026-12-01

IGDB fills `games`. It is the only integration here whose credentials belong to
a **different company**: IGDB authenticates through Twitch, so the two secrets
come from a developer application registered at
[dev.twitch.tv/console/apps](https://dev.twitch.tv/console/apps), not from
igdb.com, and both must be set or the client fails closed to `None` without
calling out.

Three things make `igdb.py` a genuinely different client rather than a copy of
`comicvine.py`, and its module docstring says so:

1. **Queries are POSTs with an APIcalypse body**, not GETs with query params.
   The body is a small DSL — `fields a,b; where id = 5; limit 10;` — sent as
   the raw request body.
2. **Auth is a refreshed OAuth bearer token**, not a static key. `_get_token()`
   POSTs `client_id` / `client_secret` / `grant_type=client_credentials` to
   `https://id.twitch.tv/oauth2/token`, caches `{token, expires_at}` in a
   module-level dict, and refetches only once the token is within
   `TOKEN_EXPIRY_MARGIN` (60 s) of expiry — so a Fill run over 300 games costs
   one Twitch call, not 300. Every IGDB request then sends both
   `Client-ID: <client id>` and `Authorization: Bearer <token>`. No other
   client in this app refreshes anything.
3. **The rate limit is 4 requests/second** — Tenrai's shape, not Comic Vine's
   hourly quota — so `IGDBRateLimiter` is a sliding window and the pipeline
   spec gets **no `budget`**: there is no quota to exhaust part-way through a
   run.

| Item | Value |
|---|---|
| Endpoints | `POST /v4/games` twice over: `fields …; where id = {igdb_id}; limit 1;` (`fetch_igdb_game`) and `search "{term}"; fields …; limit {n};` (`search_igdb_games`, the game and h-game pickers' search at `GET /api/game/search-igdb` and `/api/h-game/search-igdb` — single attempt, see [Add-tab picker searches](README.md#add-tab-picker-searches)). Plus `POST /v4/game_time_to_beats` (`fetch_igdb_time_to_beat`). |
| Field lists | `GAME_FIELDS` and `SEARCH_FIELDS` are the contract with `igdb_utils.py`: IGDB returns nothing you do not ask for, so a new mapped field means editing both. |
| ID from link | `extract_igdb_id` matches `api\.igdb\.com/v\d+/games/(\d+)`. A public `www.igdb.com` URL carries only a **slug**, no id, and deliberately yields `None` — a slug URL is a link, not an identifier. `apply_extract_igdb_id` runs it over `igdb_link` on every entry at the start of a Fill run. |
| Search-term safety | An APIcalypse `search` term is a quoted string, so `search_igdb_games` strips every `"` from the query before interpolating it; a stray quote would terminate the term. |
| Failure codes | 401 → clear the token cache, log, return `None`. 404 → warning, `None`. 429 → `RateLimitExceeded`, retried. 5xx → warning, `None`, no retries. Same `@retry(stop_after_attempt(5), wait_exponential(1, 2, 10), reraise=False)` as every other client, on the fetchers; `search_igdb_games` goes through its own single-attempt `_search_request` instead. |

## Time to beat

This is the part that is easy to get wrong, and all three details were checked
against IGDB's published reference:

- The resource is **`game_time_to_beats`**, plural. The singular `time_to_beat`
  resource of earlier API versions **no longer exists**.
- It is filtered on **`game_id`**, not `id` — `id` is the time-to-beat
  record's own primary key, so `where id = <game id>` silently returns the
  wrong row or none.
- `hastily`, `normally` and `completely` are **integers in SECONDS**.
  `fetch_igdb_time_to_beat` divides each by `SECONDS_PER_HOUR = 3600.0` and
  rounds to one decimal before returning `hltb_main` / `hltb_main_extra` /
  `hltb_completionist`, because those columns are hours. Storing them raw
  would put `162000` in `hltb_main`.

Most games have no submissions at all, so `None` here is ordinary and not a
failure. These figures — despite the `hltb_*` column names, which predate the
integration — come from IGDB, not from HowLongToBeat, which publishes no
official API. HowLongToBeat is searched for one thing only, the game's page
link — see [HowLongToBeat](howlongtobeat.md).

## Mapping — `map_igdb_to_game_data`

| IGDB field | Mapped key | Written to | Rule |
|---|---|---|---|
| `name` | `name` | nothing | Mapped but **never written**: `game_name_en` is the entry's identity and often a deliberate shorthand. |
| `summary` | `summary` | nothing | Mapped but **not stored** — `games` has no summary column by design; a synopsis belongs in the entry's notes, written by hand. |
| `first_release_date` | `release_date` | `games.release_date` | Unix seconds read as **UTC** (a local-time read would shift a midnight release by a day), then `app.utils.release_date.normalize`; fill-only |
| `url` | `igdb_link` | `games.igdb_link` | fill-only |
| `cover.url` | `cover_image_url` | cover download | `t_thumb` swapped for `t_cover_big_2x` in the path, protocol-relative `//` prefixed with `https:`; fill-only, and done **last** so a download failure cannot cost the cheap columns |
| `involved_companies` where `developer` | `developers` | `media_credit` role `studio` | only when the entry has no studio credit yet — a game's developer **is** its studio. Credited **only when a studio of that name already exists**: IGDB never creates one. A name matching no studio, or several, is skipped and logged as a warning |
| `involved_companies` where `publisher` | `publishers` | `media_credit` role `publisher` | only when the entry has no publisher credit yet, and **only for an existing publisher**, as the developer; a credited publisher is offered on the entry's type (its scope is widened) |
| `genres.name` / `themes.name` / `game_modes.name` | `genres` / `themes` / `game_modes` | `media_tag` fields `game_genre` / `game_theme` / `game_mode` | raw **English**, translated by the alias layer — see below |
| `platforms.name` | `platforms` | `media_tag` field `game_platform` | raw **English**; each console's IGDB name is an alias of the console and of its family, so `PlayStation 4` resolves to `PlayStation` and `PS4`, and a family two consoles share (`PlayStation 4`, `PlayStation 5`) is kept once. Stored through `replace_tags`, so the main platforms (families) come first, in their fixed order: `PlayStation 4, PlayStation 5, PC (Microsoft Windows)` is stored as `PC, PlayStation, PS4, PS5, Windows` |
| `parent_game` | `parent_igdb_id` | `games.base_game_id` | a bare IGDB id; resolved against the database by the autofill |

A company that is neither a developer nor a publisher (a porting or supporting
studio) is dropped: it is not a credit this project keeps, and crediting it as
a developer would be wrong.

## Autofill — `autofill_game_from_igdb`

**One function for game and h-game.** It takes a `Game` or an `HGame` row and
works out the owner type from the model (`MEDIA_TYPE_FOR_MODEL`): credits,
tags and the cover are written under that type, a credit role or tag field
whose scope does not include it is skipped - an h-game takes the `studio`
credit and the `game_genre` / `game_theme` tags, never `publisher`,
`game_mode` or `game_platform` - and the DLC parent is looked up in the
entry's own table. `autofill_game_from_steam` is shared the same way and
writes a column only when the entry's table has it, so an h-game gets prices
and achievements but never `hours_played` or a Metacritic score.

**`cover=False` holds the cover back.** The h-game fill passes it, because
IGDB is an h-game's last cover source rather than its first: IGDB still runs
before Steam, so it can hand Steam an appid, and its cover is fetched
afterwards by `autofill_game_cover_from_igdb` - one more IGDB game request,
made only when neither DLsite nor Steam supplied a cover. Game's fill never
passes it: a game's cover is IGDB's first, and Steam's only as the fallback.
IGDB's cover still comes before Steam's header image on both tables, because
that one is landscape. See [DLsite](dlsite.md) for the whole h-game order.

**Fill-only throughout**, and the whole body sits in one
`try: … except Exception as e: logger.error(...)` that also reports the
failure with `fetch_failed`, as every other autofill does, so Steam still
runs and the entry is reported - see
[A failed fetch](README.md#a-failed-fetch).

The one rule unique to games is the **alias translation**. IGDB speaks English;
the tag vocabulary is Chinese. Each genre/theme/mode/platform value goes through
`resolve_option_aliases(db, category, "igdb", english)`, which returns every
value carrying that alias, ignoring case and surrounding spaces - one, except in `Game Platform`, where a console's
name names the console and its family - and a value with **no
`system_option_alias` row is logged and skipped** — never stored raw, never
invented, never dropped silently. A new IGDB genre is supposed to surface as a
gap to fill on the Options admin page.

The developer and publisher follow the same rule against their own tables:
`match_existing_credits` looks each name up with `find_studio` /
`find_publisher`, which never write, and a name matching **no row, or
several**, is logged and skipped. IGDB creates no company - a game's companies
are made from the Studio and Publisher tabs, and the next Fill credits them.
The same holds on an h-game's developer.

That choice is why `has_missing_values_game` (`app/services/domain/checking.py`)
reads **columns only** — `GAME_FIELDS_TO_FILL` is `igdb_link`, `release_date`,
`cover_image_file` and the three `hltb_*` columns — and takes no `db` argument.
Including the genre/theme/mode tags would leave a game whose genre has no alias
yet permanently "needs filling", re-requested on every single run.

`parent_game` is why IGDB was chosen over RAWG: when the parent game is already
in the database (matched on `igdb_id`, excluding the row itself), Fill sets
`base_game_id` and the DLC links itself up. A parent not yet entered leaves the
column null, which is exactly why `base_game_id` is nullable even for a DLC.
IGDB sets `parent_game` on a remaster or an edition too (Spider-Man Remastered
names Spider-Man), so the parent is adopted only when the entry's `game_type`
is not `Base Game`: a Base Game with a parent violates `ck_games_base_no_parent`,
and the failed flush would roll back the entry's whole fill, cover included.

**Replace runs IGDB too, and it stays fill-only there** — nothing in an IGDB
record drifts, so a Replace keeps every value already set, as the MAL Replace
keeps everything but its scores. It runs because it can supply the appid
Steam keys off: one Replace finishes an entry that carries only an IGDB link.
See [Steam](steam.md) and the game row in [Which pipeline calls which
service](README.md#which-pipeline-calls-which-service). Games are in Fill All — there
is no hourly quota to protect.
