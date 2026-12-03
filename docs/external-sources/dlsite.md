# DLsite

Last verified: 2026-12-03

DLsite fills three things on an **h-game** only, all fill-only: the
`release_date`, the circle or brand as the **`studio` credit**, and the
**cover**. It publishes no API; `app/services/integrations/dlsite.py` reads
the JSON the storefront's own pages load:

```
GET https://www.dlsite.com/maniax/api/=/product.json?workno=<product id>
```

It answers a list holding one product record, or `[]` for an id it does not
know. `fetch_dlsite_product` raises `RecordNotFound` on `[]`, as `_request`
does on a 404, so the autofill can tell "DLsite has no such product" from
"DLsite could not be asked", which is a `None`. The `maniax` path
serves every catalogue - a doujin `RJ` work, a commercial `VJ` work and a
`BJ` book alike - so nothing routes on the id's prefix. No key and no cookie:
adult works are served without the `adultchecked` cookie the HTML pages want,
and the image CDN (`img.dlsite.jp`) serves the cover without a `Referer`.

| Concern | Behaviour |
|---|---|
| Keyed by | The product id (`RJ`/`VJ`/`BJ` and six or eight digits) read out of `dlsite_link_jp`, else `dlsite_link_tw` - `dlsite_product_id_for` in `app/utils/dlsite_utils.py`. There is no id column. The two links name the same product: DLsite's Traditional Chinese storefront is the same page with `?locale=zh_TW` (`.../product_id/RJ173356.html/?locale=zh_TW`). A JP link carrying no id does not hide a TW one that does. |
| Throttle | None published, so requests are spaced by `MIN_INTERVAL` (1 s) as a courtesy. One product request per h-game. |
| Retry | As in [Shared behaviour](README.md#shared-behaviour): 5xx and an answer that is not a list are a `None`, 404 raises `RecordNotFound` (not retried), and 429 and network errors are retried. |
| Failures | `autofill_h_game_from_dlsite` catches, logs and reports with `fetch_failed` - see [A failed fetch](README.md#a-failed-fetch): an unknown or withdrawn id (`[]` or a 404, `RecordNotFound`) as `DLsite: fetch failed (no such record)`; a `None` or spent retries (`RetryError`) as `DLsite: fetch failed (unavailable)`; anything else with the exception's message. An h-game whose DLsite links carry no product id is not asked and reports nothing. |

## Mapping — `map_dlsite_to_h_game_data`

| DLsite field | Written to | Rule |
|---|---|---|
| `regist_date` (`"2016-03-17 00:00:00"`, the day the work went on sale) | `release_date` | Truncated to the ISO day. Fill-only; a stored date short of a day is completed when it agrees ([the date rule](../business-rules.md#5-missing-value-checks-that-drive-fill-checkingpy-utilspy)). |
| `maker_name` | the `studio` credit | The circle of a doujin work, the brand of a commercial one. Written through `replace_credits(db, "h-game", ...)` - a studio of that name already on file is credited, otherwise one is created under its English name, unlike IGDB's developer, which is credited only when it exists - and only when the entry has no studio credit yet. Taken whole, never split. |
| `image_main.url` (protocol-relative, `//img.dlsite.jp/...`) | `cover_image_file` | Given an `https:` scheme and downloaded under `h-game/`, only when the entry has no cover. |

## The h-game order, and why the cover comes DLsite, Steam, IGDB, Steam's header

Every write here is fill-only, so the order the sources run in **is** the
priority. `_fill_h_game` (`app/services/pipelines/specs.py`) and
`apply_single_replace_h_game` (`app/services/domain/post_processing.py`) run:

1. `autofill_h_game_from_dlsite` - release date, studio, cover.
2. `autofill_igdb_id_from_link` - the `igdb_id` of an entry that has only a
   public IGDB link, looked up by its slug ([IGDB](igdb.md#the-id-from-a-public-link)).
   Then `autofill_game_from_igdb(..., cover=False)` - everything IGDB writes
   except the cover, including the appid Steam keys off.
3. `autofill_game_from_steam` - prices, achievements and the Metacritic link
   (Replace derives the SteamDB row just before it, as for a game, and a
   single action skips it when the storefront window is spent), then
   `autofill_hltb_source`, the HowLongToBeat link and the three completion
   times ([HowLongToBeat](howlongtobeat.md)).
4. `autofill_cover_from_steam` - the library capsule, if there is still no
   cover.
5. `autofill_game_cover_from_igdb` - IGDB's cover, if there is still none.
6. `autofill_cover_from_steam_header` - Steam's landscape header image, if
   there is still none (and not on a single action that skipped Steam).

So the cover is DLsite's, else Steam's capsule, else IGDB's, else Steam's
header image; the release date and the studio are DLsite's before IGDB's. The
Calculate page's missing-cover tool follows the same four cover steps for an
h-game with a DLsite id, an appid or an `igdb_id`.

## Eligibility and Replace

`has_missing_values_h_game_dlsite` (`app/services/domain/checking.py`) is
one of h-game's `fill_eligible` clauses, beside game's four (IGDB's columns,
the IGDB slug lookup, Steam, HowLongToBeat): an entry whose
DLsite link carries a product id and whose `release_date`, cover or studio
credit is blank (`H_GAME_DLSITE_FIELDS_TO_FILL`,
`H_GAME_DLSITE_LINK_FIELDS_TO_FILL`). An entry with only a DLsite link - no
`igdb_id`, no appid - is therefore picked up by Fill and Fill All. h-game's
`replace_select` includes `dlsite_link_jp` and `dlsite_link_tw`, and DLsite
stays fill-only under Replace: nothing in its record is overwritten.
