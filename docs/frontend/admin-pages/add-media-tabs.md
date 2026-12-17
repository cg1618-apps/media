# Add page: media tabs

Last verified: 2026-12-16

What every media tab shares - the two search boxes, the section order, the
marks section, the one `POST` with the credits, tags and cast inside it, and
the enrichment after it - is in [/add](add.md#entry-form-layout),
[autofill and external search](add-autofill.md) and [saving](add-saving.md).
This page holds what four of the tabs add to it. Each exports its
`<Type>LineageFields` and `<Type>FormBody`, which the Modify tab renders too.

## Game tab

`GameAddTab.jsx`. The external search is IGDB
(`GET /api/game/search-igdb?q=&limit=10`). IGDB is Fill's only handle on a
game, so the admin links the right entry here before saving.

### IGDB and Steam ids

**`igdb_id` has its own input, beside `igdb_link`**, because the picker stores
IGDB's public `www.igdb.com/games/<slug>` URL, which carries no id; so the
picker writes the id itself. A public link pasted by hand with the id left
blank saves with `igdb_id` null; the enrichment after the save (and Fill) then
looks the id up by the link's slug
([external-sources/igdb.md](../../external-sources/igdb.md#the-id-from-a-public-link)).

**`steam_appid` sits beside `steam_link`.** There is no Steam picker, but the
id rarely stays null: it is read from a store URL in `steam_link`
([D1](../../business-logic/D1-logic-that-does-work.md#ids-read-from-links)),
and the IGDB fetch writes the pair from `external_games` when the entry has
neither yet. Steam itself never writes `steam_appid` / `steam_link`.

`gameFieldsPayload` (`lib/payloads.js`) sends both ids as ints;
`fieldMeta.js` marks them `defaultable: false`, since an identifier is
per-entry by definition.

### The form

In the canonical order:

- the five names; the two Metacritic scores;
- status, rating, hours, achievements, completion;
- Information: **Main / Remake** (`is_main` over `GAME_IS_MAIN`, starting on
  Main), game type, a **Base Game** `ComboBox` that never offers the row being
  edited (`ck_games_not_self_parent`), release status, release date, current
  patch, the three HLTB tiers (typed by hand: no source fills them) and the
  platform, mode and combat vocabularies;
- Genre, Theme and Label;
- Production: Developer is a **studio** row, Publisher a **publisher** row
  offered from the `game`-scoped list (a typed name that matches no company
  creates it on save, as Anime's studio does); director and composer are people
  scoped to `game`;
- the three **Prices** (the MSRP per region) and **Copies** (below);
- **Cast** (`CastEditor` with `mediaType="game"`, seiyuu included): neither
  **Import cast from…** nor the MAL import is offered; **Sync from original**
  is;
- the IGDB and Steam ids and links with the sources; cover.

**The platform list** offers the six main platforms first. Picking a platform
console picks its family too, the main platforms stay ahead of the consoles in
the field, and a family stays picked while one of its consoles is
(`lib/gamePlatforms.js`).

## H-Comic tab

`HComicAddTab.jsx`, offered only to a session that can see the gated type
(`AdminTabBar` filters every tab list through `visibleByType`, so Add, Modify,
Delete and Form Defaults agree).

**Region comes first**: until JP or KR is chosen only the fields both regions
share are offered, and choosing one reveals its own (`lib/hComicRegion.js`):

| | Fields |
| --- | --- |
| Both | EN / CN / Alt names, serialization status, club, 繪師 (artists), the three H Genre tag fields, reading status, rating, usefulness, release / end date, the cast (no seiyuu column), sources |
| JP | JP name, originality, animation status, series number, page total, pages read |
| KR | KR name, chapter total, chapters read, chapters behind the official source, author, official source |

- **Franchise.** The picker (`FamilyLineageFields`, shared with the Hentai and
  H-Game tabs) offers the restricted family's franchises - **H-Comic, Hentai
  and H-Game**, so an h-comic can join the franchise of the hentai that adapts
  it, or a doujin franchise holding all three. A new franchise typed there is
  created as `H-Comic`; the server refuses an h-comic in any other family.
- **Submit** needs a region, and blanks what the region does not use
  (`clearedForRegion` - names are kept). The enrichment then fills from Tenrai
  when a MAL link was given.
- **MAL ID** is read-only beside the MAL Link: it is derived from the link.
- **Labels.** The content-label picker shows the `h-comic` label checked and
  locked: every entry carries it, and the save adds it back.
- The form never sends `highlight_group_order` - it is each viewer's own,
  written through `PUT /api/me/highlight-group-order`.

**Restricted sources are prefilled per region.** The form starts with what both
regions prefill - built-in, `禁漫天堂` on JP, and that plus the six KR names
(`污汙漫畫`, `漫小肆ikanhm`, `ToonGod`, `Anime Planet`, `MANGA18`, `MANGADNA`)
on KR. Choosing a region adds its missing names and drops the old region's
while they are still untouched (a prefilled name with no url); anything typed
stays (`lib/restrictedSources.js`). A `region` default starts the form on that
region's prefill.

## H-Game tab

`HGameAddTab.jsx`, gated like the H-Comic tab. It is the Game tab reshaped for
`h_game`, its IGDB search pointed at `/api/h-game/search-igdb`.

- **Franchise.** The same restricted family as the H-Comic tab, so an h-game
  can join a doujin franchise holding h-comics and hentai. A new franchise
  typed there is created as `H-Game` (`H_GAME_FRANCHISE_TYPE`); the server
  refuses an h-game in a mainstream franchise.
- **Base Game** offers h-games only (the self-FK is on `h_game`) and never the
  row being edited.
- **My Tracker**: status, rating and **usefulness**, achievements and Steam
  progress sync, completion level, **All Endings** and **All CG**.
- **Information**: Main / Remake, game type, base game, release status, release
  date, current patch, the three HLTB tiers, **play style**, series number,
  **Language** (one choice) and **Platform** (`ChoiceChips`: where it is sold;
  not Game's hardware Platform tag, and never filled from IGDB).
- **Genres**: **Genre** (`h_game_genre`) and **Theme** (`h_game_theme`), drawn
  from the gated `H Game Genre` and `H Game Theme` vocabularies - h-game's own,
  not game's, and hand-entered: no source fills them, and a value typed that
  the vocabulary lacks is created on save - and the three H Genre fields, all
  five tags scoped to `h-game`. The section's tag replace covers Genre and the
  three H Genre fields.
- **Presentation**: art style, H 演出 art style, H 演出形式, dialogue audio and
  sound effect, each a `ChoiceChips` list with None (`[]`) and Unknown (`null`)
  as separate answers.
- One credit, the **Developer** (a studio row); the six prices; **Copies**
  (gated on `self.list` as on Game); IGDB id and link, Steam appid and link, the
  two **DLsite** links and the sources; cover.

No hours played, Metacritic, All Achievements or All Collected - `h_game` has
none of them. The enrichment asks DLsite, IGDB and Steam. The `h-game` label is
checked and locked in the picker.

## Hentai tab

`HentaiAddTab.jsx`, gated like the H-Comic tab. The external search is MAL's,
pointed at `/api/hentai/search-mal`. It is simpler than h-comic's: no region,
and cartoon's episode pair for progress (**Total Episodes** and **Episodes
Finished**, no previous or special count).

- **Franchise.** The same restricted family, so a hentai can join the franchise
  of the h-comic it adapts. A new franchise typed there is created as `Hentai`
  (`HENTAI_FRANCHISE_TYPE`).
- **Fields**: the five names; source material, originality, series number and
  the three H Genre fields; credits (**Studio**, **Director** and **Author**);
  airing status and release date; watching status, rating and **usefulness**;
  total and finished episodes and **Paused at**; the **MAL link**; sources and
  cover.
- **Cast** is `CastEditor` with the seiyuu column, as on anime.
- **There is no MAL id input**: the id is derived from the link, and
  `hentaiFieldsPayload` sends an id only beside one (a MAL pick sets both).
- The form starts with the restricted source `Hanime1` (the built-in pick).
- The enrichment asks Tenrai; the AniDB Link is kept as typed and nothing
  fetches from it. The `hentai` label is checked and locked in the picker.

## Copies editor

`components/forms/GameCopiesEditor.jsx`, one row per copy owned or wanted:
storefront, ownership, format, acquisition, price paid + currency, acquired
date, sell price + currency, hours played, remark, with a drag grip (ArrowUp /
ArrowDown on it moves a row one place) and remove. The parent owns the rows;
every change renumbers `position` 1..n.

`acquired_date` is free text, not a date picker, because it carries the same
partial precision `release_date` does (invalid values are flagged with a danger
border). The entry's Ownership is [derived from these
rows](../../business-logic/R14-game-copies-and-prices.md#a-games-ownership),
not typed.
