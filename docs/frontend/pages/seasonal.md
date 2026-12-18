# SeasonalOverall — `/seasonal` · SeasonalDetail — `/seasonal/:seasonal_id`

Last verified: 2026-12-16

Behaviour: [P4](../../business-logic/P4-reading-pages.md#seasonal-pages).

Files `pages/public/SeasonalOverall.jsx`, `SeasonalDetail.jsx`.

## With a list

- **Overall** loads `/api/seasonal/current-season`, `/api/seasonal/`, the
  franchises, and `/api/anime/?airing_season=` for the current and next season.
  The header is the **Seasonal** title alone; the Current Season tab names the
  season. Its tabs:
    - **Current Season**: Completed / Watching / Planned / Might Watch /
      Dropped, with a `RatingDistributionBlock`
    - **Next Season**: Watch When Airs / Plan to Watch / Might Watch / Other
    - **All Seasons**: a year × WIN/SPR/SUM/FAL table linking `/seasonal/{id}`
- **Detail** loads `/api/seasonal/{id}`, `/api/anime/?airing_season={id}` and
  the franchises, with prev/next season arrows, a `RatingDistributionBlock`,
  and the sections Completed / Watching / Watch When Airs / Plan to Watch /
  Might Watch / Dropped. The hero's **Planned** figure is `entry_planned`,
  which counts both planned statuses together.
- **Cards** are the dashboard's, steppers included
  ([Progress steppers](dashboard.md#progress-steppers)), with **MAL
  {mal_rating}** in the chip row (titled "MAL score", absent when the anime has
  none).
- **Seasonal Rating** is a select, saved as the account's own season row with
  `PATCH /api/seasonal/{id} { my_rating }`.

## Without a list

Each page is its `…Catalogue` component, and neither reads `/api/seasonal/` or
`/api/franchise/`.

- **Overall** reads `/api/seasonal/current-season` and
  `/api/seasonal/catalogue` (every season the viewer's visible anime aired in,
  with its count), then the current and next seasons' anime. A season tab shows
  its anime in one grid with no status split
  (`components/seasonal/CatalogueSeasonGrid.jsx`, best MAL score first), a Total
  figure, and no season rating or rating distribution. **All Seasons** is the
  year × season table built from the catalogue's seasons, each cell with its
  count.
- **Detail** reads only `/api/anime/?airing_season={id}` and draws the same grid
  under the prev/next arrows.

## For an editor

`isAdmin` sees a hint to set the current season under Admin → System Config when
none is set and, on Detail, two buttons that act on the whole season
(`components/tracker/SeasonBulkActions.jsx`). Each asks first and reloads the
page when done:

- **Autofill & update** runs the anime detail page's own Autofill & update
  (`POST /api/data-control/replace/anime/{id}`) for every anime in the season
  with a `mal_link`, one request at a time, the button counting `Autofilling
  3/12…`.
- **Mark finished airing (n)** sends
  `PATCH /api/anime/{id} { airing_status: "Finished Airing" }` for each anime
  still `Airing` or `Not Yet Aired`, and is not shown when there is none.

A toast reports how many succeeded, names each anime whose sources warned with
its reasons and each failure with the server's `detail`: red when any failed,
yellow when some only warned, green otherwise.
