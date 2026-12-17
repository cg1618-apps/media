# Plan and Future Releases

Last verified: 2026-12-16

## FutureReleases — `/future-releases`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#future-releases-page-and-its-release-button-bolt).

File `pages/public/FutureReleases.jsx`. `useMediaList("anime")`,
`useMediaList("franchise")` (with a list only: it feeds the expectation sort),
`useApiQuery(["api","seasonal","current-season"], "/api/seasonal/current-season")`,
and lazily per tab `anime-movie`, `movie` (`{ limit: 2000, release_status: "Not Released" }`),
`tv-show`, `cartoon`, `game`, `book`, `manga`. Tabs Anime / Anime Movies /
Movies / TV Shows / Cartoons / Games / Books / Manga. Each type's list is the
ordinary list endpoint, so a viewer without its `media_type.*` key reads an
empty list and the tab says there is nothing upcoming, as every tab does.
The Anime, Anime Movies, TV Shows, Cartoons and Games tabs keep what is not
out yet the way orders read it (`isUnreleased` in `lib/comingNext.js`): the
type's status when one is set (`Not Yet Aired`; `Not Released`; a game's
`Unreleased`, so `Early Access` is already out and `Cancelled` never comes),
and with no status set, a main release date after today. TV Shows also keeps
an `Airing` show. The Movies tab reads it the same way - `Not Released`, or
no status and the main date (`release_date_tw`, else `release_date_usa`)
after today - groups by that date's year and orders every group by it in
both views, an undated `Not Released` movie under TBD, last. Anime keeps what is not out from the
current season onward, grouped "Spring 2025" / year / TBD with type chips;
anime movies group by release year. Games are grouped by the year of
`release_date` with TBD last, and sorted inside a year
by that date, so a full date precedes a bare year. Every card, on every tab,
is `FutureReleaseCard` - the card the Plan page's future-releases section
draws too (see [components.md](../components.md)): the type at the cover's top
left, the viewer's own franchise expectation at its top right (each tab hands
it the franchise list), and each type's dates under the title. The status
select is drawn for a holder of `self.list` and the release bolt for an editor
(`isAdmin`); `onUpdated` patches the `["media-list", type]` caches. The bolt
runs the detail page's release flow: the release details the entry is still
missing (`releaseDetailFields`) are asked first in `ReleaseDetailsModal`, all
optional, Cancel writing nothing; then the work is marked `Airing` (Anime, TV
Show, Cartoon; an anime or cartoon whose airing type is `Movie` →
`Finished Airing`) or `Released` (Anime Movie, Movie, Game), with the details
filled in. The editor's own status moves with it: Watch When Airs / Watch
When Released → Active Watching, Play When Released → Active Playing, Plan
to Watch on an airing type → a prompt (Active, Passive, No change); any other
status stays.
**With a list**, anime and anime-movie groups are ordered by the viewer's
status (Watch When Airs or Watch When Released, Plan to Watch, Might Watch) and then franchise
expectation, and under each card a **Planned** chip (any plan flag) is drawn
from the fields the list response carries; being on the list at all is not
marked, since the card's status select already says it. **Without one**, every group is in release-date order
(`primaryReleaseValue` + `releaseScore`, undated last) and no chip is
drawn.

**Books and manga** have no release status, so they are upcoming by date
alone, against today in the viewer's own calendar
(`isUpcomingReleaseDate` in `lib/releaseDate.js`): a partial date stays
upcoming through the last day of the period it names - `2026-11` until
November is over, `2026` until the year is - and a date that is today still
counts. A date that has passed drops off; the detail page still shows it.

- **Books** lists a book whose own `release_date_jp` or `release_date_tw` is
  upcoming, and a book with a unit whose `release_date_jp` or
  `release_date_tw` is. The units come in the book list's own payload. The
  card carries the book's type and date; under it is each upcoming unit by
  its name (`name_cn` / `name_en`, else its `display_key`), its cover
  thumbnail and its dates (`components/info/BookUnitParts.jsx`). A unit
  already out is not listed, though its book is.
- **Manga** lists a manga whose `next_vol_release_date_jp` or
  `next_vol_release_date_tw` is upcoming; its card carries "Next vol." with
  both dates.

Both group by the year of the row's earliest upcoming date - the book's own
or a unit's, whichever comes first - and order a year by that date, then by
name; every row is dated, so there is no TBD group. A book or a manga has
no waiting status and no release status, so its card keeps the
reading-status button and draws no bolt.

## Plan — `/plan`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#plan-page-plan).

Files `pages/public/Plan.jsx`, `pages/plan/usePlanData.js`, `PlanWatchNext.jsx`,
`PlanToRewatch.jsx`, `PlanToWatchFuture.jsx`, `PlanNextCard.jsx`.
`usePlanData` runs a `useMediaList` for franchise, series and each of the twelve
entry types (`h-comic`, `h-game` and `hentai` each enabled only for a session that can see it)
and `usePlanNextRows` (`hooks/usePlanNextRows.js`, the query `["plan-next"]`
on `GET /api/plan-next/`) — deliberately not a media-list key. Rows are
decorated with a `bucket` (`utils/planNext.js`: `entryBucket` for an entry
row, `groupRowBucket` for a series or franchise row - a comic series row by
the series' size group) and a cover for franchise/series scopes, the
franchise's borrowed from its media entries of every type the viewer may see.

The page is the three sections with a **table of contents** on the right on
xl+ screens (`TableOfContents`) and, below xl, the same main rows as a line of
chips pinned under the nav (`ContentsBar`), as on a detail page; an anchor's
offset is the nav plus the pinned bar. The rows are **Do next**, **To redo**
and **Future releases**, then one level-2 row per year group the
future-releases section draws (`planTocItems`); Do next and To redo list
nothing under them, since their groups change with the tab.

Every card's name takes up to two lines (`line-clamp-2`) and reserves both,
so a row of cards lines up. A series or franchise row carries a **Series** or
**Franchise** badge at the cover's top left (`SCOPE_LABELS`); an entry row
carries none.

- **Do next** (`PLAN_TABS`, `kind === "next"`, grouped by `planNextGroups`,
  with manga's empties under "其他"). The **Anime** tab's headings are
  **12 EP**, **24 EP** and **30+ EP** - a TV anime or an ONA of 6+ episodes
  banded by its own episode total, never its series' - then **Movie** (a media
  entry whose `airing_type` is Movie) and **Other** (an OVA, OAD, Special, an
  ONA under 6 episodes, no airing type, an unknown total, and a series or
  franchise row with no size group). The **Game** and
  **H-Game** tabs group by the plan row's own `platform_group` - PC, Console,
  Handheld Console, Switch (`PLATFORM_GROUPS`), then the rows with none under
  "Ungrouped" - and each such card carries a picker beneath it, outside the
  card's link (`components/plan/PlatformGroupSelect.jsx`), that PATCHes
  `/api/plan-next/{id}` (`usePlanPlatformGroup`) and refetches `["plan-next"]`;
  the game's or h-game's detail page offers the same picker. **H-Comic** and
  **Hentai** are ungrouped; each gated tab is drawn only for a session that
  can see the type, and hentai is queued at entry scope only.
- **To redo** (`REWATCH_TABS`, scopes Franchise → Series → Entries via
  `scopesFor`; h-comic and hentai at entry scope only, h-game at all three as
  game).
- **Plan to do for future releases** (filters **Do when released** - Watch
  When Airs and Watch When Released, by status alone - and **Plan to do** -
  Plan to Watch on a title not out yet, read as orders read it
  (`isUnreleased`: the status, else a main release date after today), an
  anime of a season before the current one left out -, grouped by year, TBD last, each group anchored for the
  contents). The grouping is `usePlanFuture`, called by the page so the
  contents and the section read the same groups; the current season comes
  from the open `/api/seasonal/current-season`. Every card is
  `FutureReleaseCard`, the one Future Releases draws. An update bumps
  `reloadKey`, which invalidates `["media-list"]` and `["plan-next"]`.

Toggling plan flags happens on hubs, detail pages and Modify, not here; a
game's platform group is the one thing set here as well as on its detail
page. See systems/plan-next.md.
