# IGDB names for a pick

Last verified: 2026-12-12

The client and everything else IGDB fills: [IGDB](../igdb.md).

An IGDB pick on the Add page's game or h-game tab writes the id, the link and
the English name, then asks `GET /api/game/igdb-names/{igdb_id}` (or
`/api/h-game/igdb-names/{igdb_id}`) for the Chinese and Japanese names, which
the form takes only where those fields are blank. The route's answer and status
codes are [api/search.md](../../api/search.md#igdb-names). `fetch_igdb_names`
makes one request through the picker's single-attempt path, uncached:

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

IGDB's localization regions are only `ja-JP` (Japan), `ko-KR` (Korea) and
`EU` (Europe). There is **no `zh-TW` region**, so in practice CN always comes
from an alternative name; the localization is read first so that a `zh-TW`
region IGDB adds later wins without a change here.

Alternative-name comments are free text, such as `Chinese title - traditional`,
`Chinese title - simplified`, `Chinese title - translated`, `Japanese title -
romanization`, `Japanese title - stylized` and `Japanese title - original`. Of
IGDB's comments only `Chinese title - traditional` yields CN; every Japanese
one but the romanization can yield JP, the first in IGDB's own order winning.

The names are fetched only on a pick: neither Fill nor Replace writes a CN or
JP name from IGDB, and the picker search does not ask for them, so a search
stays one request.
