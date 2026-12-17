# SeasonalOverall — `/seasonal` · SeasonalDetail — `/seasonal/:seasonal_id`

Last verified: 2026-12-16

Behaviour: [P4](../../business-logic/P4-reading-pages.md#seasonal-pages).

Files `pages/public/SeasonalOverall.jsx`, `SeasonalDetail.jsx`. Raw fetch.
Overall loads `/api/seasonal/current-season`, `/api/seasonal/`,
`/api/franchise/`, then `/api/anime/?airing_season=` for the current and next
season. Tabs **Current Season** (sections Completed / Watching / Planned /
Might Watch / Dropped with a `RatingDistributionBlock`), **Next Season**
(Watch When Airs / Plan to Watch / Might Watch / Other) and **All Seasons**
(year × WIN/SPR/SUM/FAL table linking `/seasonal/{id}`). The page header is
the **Seasonal** title alone, with no eyebrow above it and no current-season
line below it - the Current Season tab names the season. Detail loads
`/api/seasonal/{id}`, `/api/anime/?airing_season={id}`, `/api/franchise/`,
with prev/next season arrows, a `RatingDistributionBlock`, and sections
Completed / Watching / Watch When Airs / Plan to Watch / Might Watch /
Dropped. The hero's **Planned** figure is `entry_planned`, which counts both
planned statuses together. Both render `DashboardCard`s with
`showMalScore`, so the chip row also carries **MAL
{mal_rating}** (titled "MAL score", absent when the anime has none) - and the same
optimistic `PUT /api/me/list/{id} { ep_fin }` (`putMyListRow`). **The
viewer's own** (`useViewScope().ownData`): a "Seasonal Rating" select →
`PATCH /api/seasonal/{id} { my_rating }`, the account's own season row, and
the steppers. **Without a list** each page is its `…Catalogue` component:
Overall reads `/api/seasonal/current-season` and `/api/seasonal/catalogue`
(every season the viewer's visible anime aired in, with its count), then the
current and next seasons' anime; the season tabs show the season's anime in
one grid with no status split (`components/seasonal/CatalogueSeasonGrid.jsx`:
`MediaCard`s, best MAL score first), a Total figure and no season rating or
rating distribution, and **All Seasons** is the year × season table built
from the catalogue's seasons, each cell with its count. Detail reads only
`/api/anime/?airing_season={id}` and draws the same grid under the
prev/next arrows. Neither reads `/api/seasonal/` or `/api/franchise/`.
**An editor's** (`isAdmin`): the hint to set the current season
under Admin → System Config when none is set, and, on Detail,
`components/tracker/SeasonBulkActions.jsx`, two
buttons that act on the whole season, each behind a `ConfirmModal` and each
reloading the page when done: **Autofill & update** runs the anime detail
page's own Autofill & update (`POST /api/data-control/replace/anime/{id}`)
for every anime in the season with a `mal_link`, one request at a time, the
button counting `Autofilling 3/12…`; **Mark finished airing (n)** sends
`PATCH /api/anime/{id} { airing_status: "Finished Airing" }` for each anime
still `Airing` or `Not Yet Aired`, and is not shown when there is none. A
toast reports how many succeeded, names each anime whose sources warned with
its reasons and each failure with the server's `detail`: red when any
failed, yellow when some only warned, green otherwise.
