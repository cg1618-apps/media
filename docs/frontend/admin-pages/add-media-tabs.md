# Add page: media tabs

Last verified: 2026-12-16

**Game tab.** `GameAddTab.jsx`. Two boxes, like every media tab:
`EntryAutofillSearch` over the loaded games (`applyEntryAutofill(setGmf,
"game")`, so the Game tab's auto-fill ticks on `/defaults` decide what it
copies), and under it the IGDB `ExternalSearchBox`
(`GET /api/game/search-igdb?q=&limit=10`). IGDB is Fill's only handle on a
game, so the admin links the right entry here before saving.

An IGDB pick (`applyGameIgdbPick` in `Add.jsx`, built by `makeIgdbPick`) sets
`igdb_id`, `igdb_link` and `game_name_en`, each **only where the form holds
none**, and writes nothing on a form already linked to another IGDB record
(the external search box's rule above). It then fetches the CN and JP names
IGDB holds and fills `game_name_cn` and `game_name_jp` where blank (above).
Nothing else is copied — the rest is the IGDB and Steam fetch that runs
after the create.

**`igdb_id` has its own input, beside `igdb_link`**, and both ids are typed
rather than derived. The picker stores IGDB's public `www.igdb.com/games/<slug>`
URL, while the backend's `extract_igdb_id` only parses the API shape
`api.igdb.com/v4/games/<id>` — so the picker carries the id itself. A public
link pasted by hand with the id left blank saves with `igdb_id` null; the
enrichment after the save (and Fill) then looks the id up from IGDB by the
link's slug, one request, before the IGDB fetch
([external-sources/igdb.md](../../external-sources/igdb.md#the-id-from-a-public-link)). `steam_appid` sits beside `steam_link` for the same
reason — there is no Steam picker at all, so a hand-typed `steam_link` still
needs its own id extracted before Fill can use it — but unlike `igdb_id` it
rarely stays null in practice: `steam_appid` is also written automatically,
either by `extract_steam_appid` parsing a store URL out of a hand-typed
`steam_link` before every Fill, or by Fill Game itself, whose IGDB half reads
the appid from `external_games` and writes the pair when the entry has
neither yet. Steam itself never writes `steam_appid`/`steam_link` — it only
reads the appid IGDB (or the admin) already supplied. `gameFieldsPayload`
coerces both to ints
(`lib/payloads.js`); `fieldMeta.js` marks them `defaultable: false`, since an
identifier is per-entry by definition.

The rest of the form is `GameFormBody`, exported from the same file, in the
canonical order (see "Entry form layout" above): the five names; the two
Metacritic scores; status, rating, hours, achievements, completion and the
Play Next / To Replay flags; Information - **Main / Remake** (`is_main` over
`GAME_IS_MAIN`, starting on Main), game type, a **Base Game** `ComboBox`
that never offers the row being edited (`ck_games_not_self_parent`), release
status, release date, current patch, the three HLTB tiers (typed by hand: no
source fills them) and the platform,
mode and combat vocabularies - the platform list offers the six main
platforms first, picking a platform console picks its family too, the main
platforms stay ahead of the consoles in the field, and a family stays picked
while one of its consoles is (`lib/gamePlatforms.js`); Genre, Theme and Label; Production (Developer
is a **studio** row, Publisher a **publisher** row offered from the
`game`-scoped list; a typed name that matches no company creates it on save,
as Anime's studio does;
director and composer are people scoped to `game`); the three **Prices** (the MSRP per region); **Copies**; **Cast** (`CastEditor`
with `mediaType="game"`, seiyuu included - and no `franchiseId` or `malLink`,
so neither **Import cast from…** nor the MAL import is offered; **Sync from
original** is); the IGDB and Steam
ids and links with the sources; cover. Submit is the one `POST /api/game/`
every media tab sends, the credits, tags and cast inside it (the save
creates the credit and tag values the form typed that do not exist yet, the
Developer and Publisher included), then the enrichment every Add tab runs
(IGDB, Steam) - see **Submit** above.

**H-Comic tab.** `HComicAddTab.jsx`, offered only to a session that can see
the gated type (`AdminTabBar` filters every tab list through `visibleByType`,
so Add, Modify, Delete and Form Defaults agree). Manga's two boxes sit at the
top: `EntryAutofillSearch` over the loaded h-comics, then the MAL
`ExternalSearchBox` pointed at `/api/h-comic/search-mal` (above). **Region comes first**: until
JP or KR is chosen only the fields both regions share are offered, and choosing
one reveals its own (`lib/hComicRegion.js`) - JP the originality, animation
status, series number, page total and pages read; KR the chapter total,
chapters read, chapters behind the official source, author and official
source. The region's own name field (JP or KR) shows beside the shared EN / CN
/ Alt names. Both regions carry serialization status, club, 繪師 (artists),
the three H Genre tag fields, reading status, rating, usefulness, release /
end date, the cast (`CastEditor`, no seiyuu column) and sources. The franchise
picker (`FamilyLineageFields`, shared with the Hentai and H-Game tabs) offers
the restricted family's franchises - **H-Comic, Hentai and H-Game**, so an
h-comic can join the franchise of the hentai that adapts it, or a doujin
franchise holding all three - and a new franchise typed there is created as
`H-Comic`; the server refuses an h-comic in any other family. Submit
needs a region, blanks what the region does not use (`clearedForRegion` -
names are kept), then sends the one `POST /api/h-comic/` carrying the
credits, tags, cast and labels (the typed people and genre values are created
inside it); the enrichment then fills from Tenrai when a MAL link was
given. The restricted
sources h-comic prefills are picked per region, and the form starts with what
both regions prefill - built-in, `禁漫天堂` on JP, and that plus the six KR
names (`污汙漫畫`, `漫小肆ikanhm`, `ToonGod`, `Anime Planet`, `MANGA18`,
`MANGADNA`) on KR. Choosing a region adds its missing names and drops the old
region's while they are still untouched (a prefilled name with no url);
anything typed stays (`lib/restrictedSources.js`). A `region` default starts
the form on that region's prefill. Modify offers the same names through the
editor's **Prefill suggested** button instead. The Links section holds the
MAL Link, the MAL ID beside it - read-only: the single-entry Replace, Fill
and Replace derive it from the link. The
content-label picker shows the `h-comic` label checked and locked: every entry
carries it, and the save adds it back. The form never sends
`highlight_group_order` - it is each viewer's own, written through
`PUT /api/me/highlight-group-order`.

**H-Game tab.** `HGameAddTab.jsx`, gated like the H-Comic tab. It is the Game
tab reshaped for `h_game`: the same two boxes at the top (`EntryAutofillSearch`
over the loaded h-games, then the IGDB `ExternalSearchBox` pointed at
`/api/h-game/search-igdb`, filling the id, the link and a blank EN name, then
a blank CN and JP name from `/api/h-game/igdb-names/{igdb_id}`), then `HGameLineageFields` and `HGameFormBody`, which the Modify tab
renders too. `HGameLineageFields` is `FamilyLineageFields` over the restricted
family, so the franchise picker offers **H-Game, H-Comic and Hentai**
franchises - an h-game can join a doujin franchise holding h-comics and
hentai - and a new franchise typed there is created as `H-Game`
(`H_GAME_FRANCHISE_TYPE`); the server refuses an h-game in a mainstream
franchise. The **Base Game**
picker offers h-games only (the self-FK is on `h_game`) and never the row
being edited. The body has the five names; My Tracker - status, rating and
**usefulness**, achievements and Steam progress sync, completion level, **All
Endings** and **All CG**, the flags; Information - Main / Remake, game type,
base game, release status, release date, current patch, the three HLTB tiers,
**play style**, series number, **Language** (one choice) and **Platform**
(`ChoiceChips`: where it is sold; not Game's hardware Platform tag, and never
filled from IGDB); **Genres** - **Genre** (`h_game_genre`) and **Theme**
(`h_game_theme`), drawn from the gated `H Game Genre` and `H Game Theme`
vocabularies - h-game's own, not game's `Game Genre` / `Game Theme`, and
hand-entered: no source fills them, and a value typed that the vocabulary
lacks is created on save - and the three H Genre fields, all five tags
scoped to `h-game`; the Genres section's tag replace covers Genre and the
three H Genre fields; **Presentation** - art style, H 演出 art style, H
演出形式, dialogue audio and sound effect, each a `ChoiceChips` list with None
(`[]`) and Unknown (`null`) as separate answers; one credit, the
**Developer** (a studio row); the six prices; **Copies** (Game's
`GameCopiesEditor`, gated on `self.list` as on Game); IGDB id and link, Steam
appid and link, the two **DLsite** links and the sources; cover.
No hours played,
Metacritic, All Achievements or All Collected - `h_game` has none of them.
Submit sends the one `POST /api/h-game/` carrying the credits, tags and
labels (the developer and tag values typed are created inside it), then the
enrichment (DLsite, IGDB, Steam); the `h-game` label is checked and locked in the
picker.

**Hentai tab.** `HentaiAddTab.jsx`, gated like the H-Comic tab. Anime's two
boxes sit at the top: `EntryAutofillSearch` over the loaded hentai, then the
MAL `ExternalSearchBox` pointed at `/api/hentai/search-mal` (above). It exports
`HentaiLineageFields` and `HentaiFormBody`, which the Modify tab renders too,
and it is simpler than h-comic's: no region, and cartoon's episode pair for
progress (**Total Episodes** and **Episodes Finished**, no previous or special
count). The form starts with the restricted source `Hanime1` (the
built-in pick), which the Sources editor also offers as a suggestion (and Modify through **Prefill
suggested**) - `lib/restrictedSources.js`. Its **Cast** section is `CastEditor` with the seiyuu column, as
on anime, saved inside the media entry's own Add or Modify request. The franchise picker is `FamilyLineageFields` over the
restricted family (**Hentai, H-Comic and H-Game** franchises), so a hentai can
join the franchise of the h-comic it adapts; a new franchise typed there is created as
`Hentai` (`HENTAI_FRANCHISE_TYPE`). The body has the five names;
classification (source material, originality, series number and the three H
Genre fields); credits (**Studio**, **Director** and **Author**); airing status and
release date; watching status, rating and **usefulness**; total and
finished episodes and **Paused at**; the **MAL link** -
there is no MAL id input, since the single-entry Replace, Fill and Replace
derive `mal_id` from the link and `hentaiFieldsPayload` sends an id only
beside one (a MAL pick sets both); sources, Watch Next /
To Rewatch and cover. Submit sends the one `POST /api/hentai/` carrying the
credits, tags, cast and labels (the studio, director, author and genre values
typed are created inside it), then the enrichment (Tenrai; the AniDB Link is kept as typed and nothing fetches from
it); the `hentai` label is checked and locked in
the picker.

**Copies editor.** `components/forms/GameCopiesEditor.jsx`, one row per copy
owned or wanted (storefront, ownership, format, acquisition, price paid +
currency, acquired date, sell price + currency, hours played, remark), with a drag grip (`components/ui/Sortable.jsx`; ArrowUp / ArrowDown on it moves a row one place) and remove. It is fully
controlled on the `BookUnitsEditor` contract: no internal state, the parent
owns `items`, the array handed in is never mutated, and every change goes out
through `onChange` with `position` renumbered 1..n. `acquired_date` is free text,
not `<input type="date">`, because it carries the same partial precision
`release_date` does (invalid values are flagged with a danger border). The
entry's Ownership is derived from these rows, not typed.
