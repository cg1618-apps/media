# IGDB

Last verified: 2026-12-03

IGDB fills `games` and `h_game`. It is the only integration here whose credentials belong to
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
| Endpoints | `POST /v4/games`, four ways: `fields …; where id = {igdb_id}; limit 1;` (`fetch_igdb_game`, the fill); `fields id; where slug = "{slug}"; limit 1;` (`fetch_igdb_id_by_slug`, the id of an entry that has only a public link - see [The id from a public link](#the-id-from-a-public-link)); `search "{term}"; fields …; limit {n};` (`search_igdb_games`, the game and h-game pickers' search at `GET /api/game/search-igdb` and `/api/h-game/search-igdb`); and `fields {NAMES_FIELDS}; where id = {igdb_id}; limit 1;` (`fetch_igdb_names`, the CN and JP names for a pick at `GET /api/game/igdb-names/{igdb_id}` and `/api/h-game/igdb-names/{igdb_id}` - see [CN and JP names for a pick](#cn-and-jp-names-for-a-pick)). The last two are single attempts - see [Add-tab picker searches](README.md#add-tab-picker-searches). No other IGDB resource is asked: completion times are HowLongToBeat's. |
| Field lists | `GAME_FIELDS` and `SEARCH_FIELDS` are the contract with `igdb_utils.py`: IGDB returns nothing you do not ask for, so a new mapped field means editing both. |
| ID from link | `extract_igdb_id` matches `api\.igdb\.com/v\d+/games/(\d+)`. A public `www.igdb.com` URL carries only a **slug**, no id, and deliberately yields `None` — a slug URL is a link, not an identifier. `apply_extract_igdb_id` runs it over `igdb_link` on every entry at the start of a Fill run, and stays pure: it never asks IGDB. An entry left with a public link and no id has the id looked up by its slug instead, one request, inside the fill ([below](#the-id-from-a-public-link)). |
| Search-term safety | An APIcalypse `search` term is a quoted string, so `search_igdb_games` strips every `"` from the query before interpolating it; a stray quote would terminate the term. |
| Failure codes | 401 → clear the token cache, log, return `None`. 404 → warning, `None`. 429 → `RateLimitExceeded`, retried. 5xx → warning, `None`, no retries. Same `@retry(stop_after_attempt(5), wait_exponential(1, 2, 10), reraise=False)` as every other client, on `fetch_igdb_game` and `fetch_igdb_id_by_slug`; `search_igdb_games` and `fetch_igdb_names` go through the single-attempt `_search_request` instead. |
| Unknown id or slug | Not an error status: IGDB answers `200 []`. `fetch_igdb_game` and `fetch_igdb_id_by_slug` raise `RecordNotFound` on it (not retried), so the autofill can tell "IGDB has no such game" from "IGDB could not be asked" - a `None` (no credentials, no token, a 401, 404 or 5xx) or tenacity's `RetryError` once the retries are spent. `fetch_igdb_names` answers `None` for it, which its route turns into a 404. |

## No completion times

IGDB is not asked for a game's time to beat. The three `hltb_*` columns are
HowLongToBeat's, read off the search result the game's HowLongToBeat link
comes from - see [HowLongToBeat](howlongtobeat.md) and
[2026-12-02-howlongtobeat-supplies-the-times.md](../notes/decisions/2026-12-02-howlongtobeat-supplies-the-times.md).
So `autofill_game_from_igdb` makes exactly one IGDB request per entry, and
`GAME_FIELDS_TO_FILL` (`app/utils/utils.py`) names no time column.

## The id from a public link

The picker writes `igdb_id` beside the public link, but a link pasted by hand
(`https://www.igdb.com/games/<slug>`) carries no id, and Fill runs on the id.
`autofill_igdb_id_from_link(game)` (`app/services/domain/autofill.py`)
closes that gap:

- It runs only for an entry with **no `igdb_id`** and an `igdb_link` that
  carries a slug. `igdb_utils.igdb_slug` reads it with
  `(?:^|[/.])igdb\.com/games/([a-z0-9-]+)` (case-insensitive, lower-cased),
  so an API URL, another page or an empty value yields `None` and costs
  nothing. An entry that has an id costs nothing either.
- It makes one request, `fields id; where slug = "<slug>"; limit 1;`
  (`fetch_igdb_id_by_slug`; a `"` in the slug is stripped), and writes the
  answer into `igdb_id`. It does not commit; the caller does.
- A slug IGDB does not know (`RecordNotFound`) is reported as `IGDB: fetch
  failed (no such record)`; an IGDB that could not be asked (`None`, or any
  exception, `RetryError` included) as `IGDB: fetch failed (unavailable)`.
  Either way `igdb_id` stays empty, and the IGDB fill that follows skips, as
  it does for any entry with no id.
- It runs immediately before `autofill_game_from_igdb` everywhere that runs:
  the single Replace (`apply_single_replace_game` / `_h_game` - the Add page's
  save, Modify's Save & Replace and the Autofill button), the bulk Replace,
  and Fill (`_fill_game` / `_fill_h_game`). Fill selects such an entry through
  a `fill_eligible` clause of its own, `needs_igdb_id_lookup(entry)`
  (`checking.py`): `igdb_id is None and igdb_slug(igdb_link) is not None`. It
  is separate from `has_missing_values_game`, which reads the columns IGDB
  fills and so needs the id first.

There is no column for the slug: the id found is stored exactly as a picked
one would be, and every later run reads it like any other.

## CN and JP names for a pick

An IGDB pick on the Add page's game or h-game tab writes the id, the link and
the English name, then asks `GET /api/game/igdb-names/{igdb_id}` (or
`/api/h-game/igdb-names/{igdb_id}`) for the Chinese and Japanese names, which
the form takes only where its CN and JP fields are blank - see
[admin-pages.md](../frontend/admin-pages.md) and
[api.md](../api.md#add-tab-picker-searches). The route needs
`manage.catalog` and answers `{"name_cn": str | null, "name_jp": str | null}`;
404 when IGDB has no game with the id, 502 (the `ExternalSearchError` message
as `detail`) when IGDB cannot be asked. `fetch_igdb_names` makes one request
through the picker's single-attempt path, uncached:

```
fields alternative_names.name,alternative_names.comment,game_localizations.name,game_localizations.region.identifier; where id = <igdb_id>; limit 1;
```

`igdb_utils.igdb_localized_names` reads the answer:

- **CN** is the name of the game's `zh-TW` localization; else the first
  alternative name whose comment, lower-cased, contains both `chinese` and
  `traditional`. A plain `Chinese title`, a simplified one and a translated
  one are **not** used: nothing says which script they are in, and the CN
  name columns hold Traditional Chinese.
- **JP** is the name of the `ja-JP` localization; else the first alternative
  name whose comment contains `japanese` and not `romaniz`. A romanization is
  the title in Latin letters, not a Japanese name.
- Either is `null` when nothing qualifies.

What IGDB holds, checked against the live API: its localization regions are
only `ja-JP` (Japan), `ko-KR` (Korea) and `EU` (Europe). There is **no
`zh-TW` region**, so in practice CN always comes from an alternative name;
the localization is read first so that a `zh-TW` region IGDB adds later wins
without a change here. Alternative-name comments are free text; the ones seen
include `Chinese title - traditional`, `Chinese title - simplified`,
`Chinese title`, `Chinese Simplified title`, `Chinese title - translated`,
`Japanese title - romanization`, `Japanese title - stylized`,
`Japanese title - translated` and `Japanese title - original`. Under the rule
above only the first yields CN, and every Japanese one but the romanization
can yield JP - the first in IGDB's own order wins.

The names are fetched only on a pick: neither Fill nor Replace writes a CN or
JP name from IGDB, and the picker search does not ask for them, so a search
stays one request.

## Mapping — `map_igdb_to_game_data`

| IGDB field | Mapped key | Written to | Rule |
|---|---|---|---|
| `name` | `name` | nothing | Mapped but **never written**: `game_name_en` is the entry's identity and often a deliberate shorthand. |
| `summary` | `summary` | nothing | Mapped but **not stored** — `games` has no summary column by design; a synopsis belongs in the entry's notes, written by hand. |
| `first_release_date` | `release_date` | `games.release_date` | Unix seconds read as **UTC** (a local-time read would shift a midnight release by a day), then `app.utils.release_date.normalize`; fill-only, and a stored date short of a day is completed when it agrees ([the date rule](../business-rules.md#5-missing-value-checks-that-drive-fill-checkingpy-utilspy)) |
| `url` | `igdb_link` | `games.igdb_link` | fill-only |
| `cover.url` | `cover_image_url` | cover download | `t_thumb` swapped for `t_cover_big_2x` in the path, protocol-relative `//` prefixed with `https:`; fill-only, and done **last** so a download failure cannot cost the cheap columns |
| `involved_companies` where `developer` | `developers` | `media_credit` role `studio` | only when the entry has no studio credit yet — a game's developer **is** its studio. Credited **only when a studio of that name already exists**: IGDB never creates one. A name matching no studio, or several, is skipped, logged, and reported as a warning on the entry: `IGDB: '<name>' matches no studio; not credited` or `IGDB: '<name>' matches several studios; not credited` |
| `involved_companies` where `publisher` | `publishers` | `media_credit` role `publisher` | only when the entry has no publisher credit yet, and **only for an existing publisher**, as the developer, with the same warnings (`… matches no publisher; not credited`, `… matches several publishers; not credited`); a credited publisher is offered on the entry's type (its scope is widened) |
| `genres.name` / `themes.name` / `game_modes.name` | `genres` / `themes` / `game_modes` | `source_value` rows of kind `genre` / `theme` / `mode`, then `media_tag` fields `game_genre` / `game_theme` / `game_mode` (or `label`, for a genre or theme aliased there), on a game only | raw **English**, recorded and translated by the alias layer — see below. Never recorded or written on an h-game |
| `platforms.name` | `platforms` | `source_value` rows of kind `platform`, then `media_tag` field `game_platform` | raw **English**, recorded and translated by the alias layer; a platform lands in Game Platform alone. Each console's IGDB name is an alias of the console and of its family, so `PlayStation 4` resolves to `PlayStation` and `PS4`, and a family two consoles share (`PlayStation 4`, `PlayStation 5`) is kept once. Stored through `replace_tags`, so the main platforms (families) come first, in their fixed order: `PlayStation 4, PlayStation 5, PC (Microsoft Windows)` is stored as `PC, PlayStation, PS4, PS5, Windows` |
| `parent_game` | `parent_igdb_id` | `games.base_game_id` | a bare IGDB id; resolved against the database by the autofill |

A company that is neither a developer nor a publisher (a porting or supporting
studio) is dropped: it is not a credit this project keeps, and crediting it as
a developer would be wrong.

## Autofill — `autofill_game_from_igdb`

**One function for game and h-game.** It takes a `Game` or an `HGame` row and
works out the owner type from the model (`MEDIA_TYPE_FOR_MODEL`): credits,
tags and the cover are written under that type, a credit role or tag field
whose scope does not include it is skipped - an h-game takes the `studio`
credit and **no tag**, never `publisher` - and the DLC parent is looked up in
the entry's own table.

**IGDB tags an h-game with nothing.** h-game is a gated type, and
`record_source_values` returns before it records or resolves anything for a
gated entry - and the four tag fields IGDB's values resolve into, `game_genre`,
`game_theme`, `game_mode` and `game_platform`, are game's alone
(`TagField.media_types` is `("game",)` for all four) besides. An h-game's
genre and theme are its own fields, `h_game_genre` and `h_game_theme`, in the
gated `H Game Genre` and `H Game Theme` vocabularies, which carry no aliases
and are hand-entered: a gated type's vocabulary is never filled from a
source, so no IGDB genre or theme is resolved, tagged or created as an
h-game value. What IGDB does write on an h-game is as on a game: the release date,
`igdb_link`, the Steam pair, the `studio` credit, the DLC parent and the
cover. `autofill_game_from_steam` is shared the same way and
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

**Fill-only for its columns, credits and cover**, the tags following the
alias layer's own rule: under Fill (`additive_tags=False`, what `_fill_game`
and `_fill_h_game` pass) a tag field that holds any tag is left alone, and
under Replace - the bulk Replace, the Autofill button, the Add page's save,
Save & Replace - each resolved option is added beside what the field holds
and nothing is removed. The whole body sits in one `try` whose
handlers log the failure and report it with `fetch_failed`, as every other
autofill does, so Steam still runs and the entry is reported - see
[A failed fetch](README.md#a-failed-fetch). It runs only for an entry with an
`igdb_id`; one without is not a failure and reports nothing. With an id:

| What happened | Reported as |
|---|---|
| IGDB answered `[]` for the id (`RecordNotFound`) | `IGDB: fetch failed (no such record)` |
| `fetch_igdb_game` answered `None` - no credentials, no token, a 401, 404 or 5xx | `IGDB: fetch failed (unavailable)` |
| The retries were spent (`RetryError`) | `IGDB: fetch failed (unavailable)` |
| Anything else that raised | `IGDB: fetch failed (<the exception's message>)` |
| A developer or publisher matching no company, or several | a warning, which does not fail the entry (above) |

`autofill_game_cover_from_igdb`, the h-game's late IGDB cover, asks for the
same id afterwards and does not report an unknown id or an unavailable IGDB
again: `autofill_game_from_igdb` ran first on the same id and reported it.

The tags go through the **alias layer** ([systems/aliases.md](../systems/aliases.md)).
IGDB speaks English; the tag vocabulary is Chinese. `autofill_game_from_igdb`
hands IGDB's genres, themes, game modes and platforms to
`record_source_values(db, game, owner_type, "igdb", ...)`, which records
each against the game (`source_value`, kinds `genre`, `theme`, `mode`,
`platform`) and resolves it for the game's type, ignoring case and
surrounding spaces - usually to one value, two in `Game Platform`, where a
console's name names the console and its family. A mode lands only in Game
Mode and a platform only in Game Platform; a genre or theme may land in Game
Genre, Game Theme or Label. A value with **no alias row is pending** -
recorded, never stored raw as a tag, never invented - and is listed on the
Alias Review page for an editor to map, give a new option or block. A
blocked value is dropped. The IGDB aliases `game_vocabulary.py` seeds cover
every type.

The developer and publisher follow the same rule against their own tables:
`match_existing_credits` looks each name up with `find_studio` /
`find_publisher`, which never write, and a name matching **no row, or
several**, is logged, skipped and reported as a warning on the entry, so a
single action's toast and a run's log row name the company to add or to tell
apart. IGDB creates no company - a game's companies
are made from the Studio and Publisher tabs, and the next Fill credits them.
The same holds on an h-game's developer.

That choice is why `has_missing_values_game` (`app/services/domain/checking.py`)
reads **columns only** — `GAME_FIELDS_TO_FILL` is `igdb_link`, `release_date`
and `cover_image_file` — and takes no `db` argument. The three `hltb_*`
columns are not in it: they are HowLongToBeat's, under a clause of their own
(`has_missing_values_hltb`, see [HowLongToBeat](howlongtobeat.md#when-it-runs-and-how-often-it-asks)).
Including the genre/theme/mode tags would leave a game whose genre has no alias
yet permanently "needs filling", re-requested on every single run. What
selects a complete game once more is the separate clause that its Game Genre,
Game Theme, Game Mode and Game Platform are all empty and no IGDB value is
recorded for it (`needs_source_values(db, id, "game", "igdb")`). A game with a
value pending review stays out until it is settled, and Fill then clears the
settled values, so a game whose fields an alias filled is not asked again.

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
