# Hubs and orders

Last verified: 2026-12-16

## Hubs — `/franchise/:id`, `/series/:id`, `/collection/:id`

Behaviour: [P4](../../business-logic/P4-reading-pages/entries-and-groups.md#franchise-series-and-collection-pages).

Files `pages/detail/FranchisePage.jsx`, `SeriesPage.jsx`, `CollectionPage.jsx`
(thin wrappers `Franchise.jsx`, `Series.jsx`, `Collection.jsx`). Chrome comes
from `components/hub/` (`HubShell`, `Crumbs` — whose `action` slot holds the
hub's **Report a problem**, beside the **待補充** badge —, `AdminStrip` — the admin-only
dashed strip, `AdminActions` with no caption, with the **Edit** link
`/modify?id=…` at its left end —, `HeroCover` with
the rating stamp and optional progress rule, cropping the borrowed cover at
its entry's focal point, `Field`, `HubTabs`, `Section` (a slip titled with the
list and its count - no grey description line under the title),
`HubLoading/HubError/HubEmpty/FilterEmpty`).

All three fetch with raw `fetch` in one effect keyed on `system_id` with a
`cancelled` flag; Franchise and Series also `setActiveTab(null)` on id change
so the first available tab is re-picked (Collection keeps "Franchises").

| | FranchisePage | SeriesPage | CollectionPage |
|---|---|---|---|
| Loads | `/api/franchise/{id}`; series, anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, **game** lists `?franchise_id=`, **h-comic**, **hentai** and **h-game** only when `franchise_type` names a type of the restricted family (`H-Comic`, `Hentai` or `H-Game`, `inFranchiseFamily`); `/api/plan-next/?scope=franchise`; parent collection lazily | `/api/series/{id}`; anime, movie, tv-show, cartoon, manga, book, comic `?series_id=`, **game** included (no anime-movie — they have no series), **h-comic** in its own effect, only for a session that can see the type, **h-game** and **hentai** likewise, and only once the parent franchise has loaded and its `franchise_type` names a type of the restricted family; `/api/plan-next/?scope=series&kind=rewatch`; parent franchise | `/api/collection/{id}`; `/api/franchise/?collection_id=`; eight entry lists, covers only — game is not among them |
| Hero badges | `TierBadge` with `franchise_type`, names, my_rating, "{x} Expectation" (these two, here and on the other two hubs, the viewer's own and drawn only for a holder of `self.list`), eyebrow "Franchise · {types} · {n} entries" (no completion percentage), a lineage row with the parent collection link only when there is one and "Series {n}" only when n > 0 (the row is gone when neither), "Plan Next: {type} ({bucket})", "To Redo · {type}" (the rewatch mark is called **To Redo** on the franchise hub only), the cover's completed/total footer | same shape with `series_expectation`, "To Rewatch/Reread/Replay" chips, parent franchise link | eyebrow "Collection", names, my_rating — no franchise count and no expectation chip; the expectation is edited in Personal Status |
| Content labels | the franchise's OWN labels as `ContentLabelChips`, with a note that they hide its series and entries; no row when it carries none | the series' own, noting they hide its entries | the collection's own, noting they hide every franchise, series and entry in it |
| Personal Status controls | Overall Rating and Expectation selects for a holder of `self.list` (`PUT /api/me/ratings/franchise/{id}`); for every holder of `self.list`, **Plan Next** `SizeGroupControls` - a per-type tick that adds or removes the viewer's own mark (`/api/plan-next`), and beside it the effective size group, as text for a member and as the derived/manual size-group select (→ PATCH `size_group_manual`) for an editor - one row per type the franchise's `franchise_type` offers, that it holds entries for, and that `scopesFor("next", type)` allows at franchise scope - the whole field is absent when none qualifies - and the **To Redo** `PlanKindToggles`, likewise the viewer's own | Overall Rating and Expectation (`self.list`, `PUT /api/me/ratings/series/{id}`); the To Rewatch / Reread / Replay `PlanKindToggles scope="series"` for every holder of `self.list`, each the viewer's own mark (no size groups at series level) | Overall Rating and Expectation (`self.list`, `PUT /api/me/ratings/collection/{id}`) |
| Related | **Related franchises** (`RelatedRecords type="franchise"`) under the hero: each related franchise as a link with this franchise's remark; an admin edits the list in place, and every franchise on it offers an **Also related to** tick for each other franchise on it - one tick per pair, shown ticked or unticked on both of its rows alike; all ticked on one added in this edit, and on one already there ticked where the two are related now - so a pair is related or unrelated in the same save (the studio and publisher pages' **Related companies** box does the same). Drawn for a reader only when something is related | **Related series** (`RelatedRecords type="series"`) under the hero, the franchise's box one tier down: related series only, each with this series' remark | none |
| Tabs | "Media" (counted): Anime, Anime Movies, Manga, Book, Comic, Movies, TV Shows, Cartoons, **Game** (sorted by `release_date` ascending) - the last ungated tab - then **H-Comic**, **H-Game** and **Hentai** (each by `series_number`, then release date; the H-Comic, H-Game and Hentai tabs each allowed by any type of the restricted family) — shown when `franchise_type` allows *and* the list is non-empty; "Extras": Characters (only with `view.character`), Order, Relations, Notes. Every media tab's My rating sort is offered only with `self.list` | Media tabs by non-empty list only; same extras, and the Relations tab gives an admin "Edit relations" → `/relations?owner=series:{id}` | "Members" → Franchises (`FranchiseCard`s), sorted `title` (default) \| `my_rating` \| `expectation` through `compareGroups`, the last two only with `self.list`, by the shared `SortControl` with its direction button; extras Order, Relations, Notes |

Plan toggles call `POST /api/plan-next/` `{ media_type, scope, kind, target_id }`
(409 tolerated) and `DELETE /api/plan-next/target?scope=&media_type=&kind=&target_id=`
(404 tolerated). Each "Media" tab shows the number of entries its list holds,
and the hero's entry total and completion bar are taken over every listed
tab: an entry counts as completed when its own type's status field
(`MEDIA_CONFIG[type].statusField` — `watching_status`, `reading_status` or
`playing_status`) holds one of `COMPLETED_STATUSES`. Both pages build the tab
row, the counts and the totals from one list of
`{ label, type, entries, offered }` rows (`lib/mediaTabs.js`,
`buildMediaTabs`), so a tab is never shown without being counted.

**Media tabs.** Both hubs draw every media tab with one
`components/hub/BelongingTab.jsx`, fed by the per-type table in
`lib/hubTabs.js` (sorts, default sort, filters, the franchise-only
group-by-series default; `applyView`, `defaultView`, `isFiltered`) and
`hooks/useHubTabViews.js`, which keeps each tab's view at page level so a
tab's filters survive switching away and back. Cards are
`MediaCard`, the same card the libraries draw. The strip opens with the
shared `SortControl` - the "Sort" caption, the select (Title, Release date,
My rating, MAL rating, …, `hubSortOptions`) and the direction button, the
direction kept in the tab's view beside the sort (`reversed`). Every sort
falls back to the type's title order, the dates and the title run low to
high and every score high to low until reversed, and My rating is offered
only with `self.list`. Each strip ends with "Clear all", which resets that
tab's filters (not its sort or grouping).

Every tab but Game and H-Game has a **Completed** All / Yes / No control
(`components/hub/TriStateFilter.jsx`, default All; Yes is a status in
`COMPLETED_STATUSES`) in place of status pills. Per type:

| Tab | Sorts (default first) | Filters besides Completed | Card (here and in the library) |
|---|---|---|---|
| Anime | release date, title, my rating, MAL | airing type (TV, Movie, ONA, OVA, Special) | no type-specific layout |
| Hentai | release date, title, my rating | none (no `airing_type` column) | no type-specific layout |
| Anime Movie | release date, title, my rating, MAL | none | JP date first, MAL score to its right, runtime (`length_min`) below; no cover stamp |
| Movie | release date, title, my rating, IMDb | none | TW date first, IMDb score to its right, runtime below; no cover stamp |
| Manga | release date, title, my rating, MAL, end date | serialization, region | no region tag on the cover |
| H-Comic | release date, title, my rating | none | no region tag on the cover |
| Book | title, my rating, MAL, release date, end date | **小說** All / Yes / No (Yes = `type` 輕小說, 小說 or 網路小說; No = anything else, untyped included) | type (`type`) top-left on the cover, opposite the rating stamp; no serialization status and no region tag; the version chip, the year range and the MAL score below the title |
| Comic | franchise hub: release date, title, my rating; series hub: title, my rating, release date, end date | franchise hub: comic type, era; series hub: serialization | comic type top-left on the cover, the rating stamp, the EN name, the release year alone at the meta line's left, then the tracker - nothing else (no CN name, volume label, era, events or platform icons) |
| TV Show | release date, title, my rating, IMDb | none | region top-left, IMDb right of the release date as the show's rating with the season's episode average in brackets ("9.5 (avg 9.4)"; the entry's own score alone when there is no show rating), no airing status |
| Cartoon | release date, title, my rating, IMDb | airing type | IMDb right of the release date, as on a TV show |
| Game | release date, title, my rating, Metacritic, Metacritic user, hours played | completion level — Main Story, Main + Extras, Completionist, Post-game, Not completed (`completion_level` empty) — **instead of** Completed; game type chips from the types the list holds, in vocabulary order | game type top-left on the cover, release date above the play-hours row, Metacritic and Metacritic user stacked on the right |
| H-Game | release date, title, my rating | as Game | game type top-left, release date in place of the play-style line; no Metacritic (no such columns) |

Extras render `HubCharacters` (below), `OrderSection` (see below),
`RelationGraph readOnly scopeType=… scopeId=…`, and `{Tier}Notes`, where the
group's 備註 remarks are written and read like every other list section.

**Characters tab.** `components/hub/HubCharacters.jsx` lists the characters
cast on the tier's entries - characters, not the cast: each character once,
however many entries it is cast on, with its own picture and overall `role`,
plus one dashed card for each of its identities cast on those entries. It asks
`GET /api/character/?franchise_id=` (or `?series_id=`), which counts only
castings on entries the viewer may see, and draws `CharacterCard`s grouped by
`characterCardsByRole` (`lib/characterCards.js`): Main, Core, Important Supporting, Supporting,
Other, then No role, each group by name with an identity right after its
character. A strip above the groups filters and sorts: kind chips
**Character** (on by default) and **Identity**, gender chips **男**, **女**
and **其他** (anything but 男 and 女, unset included; an identity is judged by
its displayed gender). Chips are multi-select with no "All" chip — within a
row, all on and all off both mean no restriction. The strip opens with the
shared `SortControl`: **Name** (default), and for a holder of `self.list`
**My rating** (S first, unrated last; an identity carries its character's
rating), applied inside each role group, with the direction button
reversing it there. Group counts follow the filters, an emptied group is hidden, and
"Clear all" turns every chip off. Offered to every viewer holding `view.character`, like the other
extras; an empty tier says so. Without the key the tab is not in the row and
`HubCharacters` never mounts, so `/api/character/` — which would answer 401 —
is not asked.

**Hero cover resolution.** Both hubs build their combined entry list from every
list the page loaded and hand it to `getFranchiseCover` / `getSeriesCover`.
A group whose `cover_entry_id` points at a type left out of the list falls
back to the placeholder in silence.

## OrderPage — `/order/:publicId`

Behaviour: [P4](../../business-logic/P4-reading-pages/entries-and-groups.md#orders-reading-and-following).

File `pages/detail/OrderPage.jsx`. GET `/api/order/lists/{id}`
(404 → "Order not found."), then the owner - whichever of collection,
franchise or series the order names (`ownerKeyOf`), read from
`/api/{collection|franchise|series}/{id}` - and its sibling lists
`/api/order/lists?{tier}_id=` (self excluded); cancellable. Shows the
breadcrumb "Collection / Franchise / Series" label and owner link, `MediaTypeFilter`, list name, badges
(`list_type`, most-recommended, Default, "{n} steps"), an **admin-only**
dashed strip (`AdminActions`, no caption) with **Edit this order** at its
left end, linking to `/orders`, `OrderGuide` (filter all / essentials / no-optional,
section blocks, list remark) and "Other orders for {owner}". The header's
`FollowOrderButton` carries the follow's importance picker. For a viewer who
follows the order, every step of the guide has a **Skip** / **Skipped**
toggle beside it (`OrderGuide`'s `skips`, read from `GET /api/order/follows`),
a skipped step's row is dimmed, and the guide's filter strip adds **Hide
skipped (n)**, which hides those steps while every other step keeps its number
from the whole order. **Clear all** ends the strip while any filter is on —
the type pick, the importance filter or Hide skipped — and resets all three.
`MediaTypeFilter` is the scope above the title drawn as type pills, in the
dashboard type filter's pill style. On a cross-type order it reads
"Cross-type" then **All** plus one toggle pill per type in the order. Picking a
type narrows the guide to that type's steps, and picking it again or **All**
restores every step. A step keeps the number it has in the whole order, and a
part keeps its box for whatever steps of the type it holds. On a single-type
order it reads "Single-type" and one static pill in the selected style, with
nothing to press. The pick lasts for the page view only and resets when
another order opens. The guide is
drawn `colourCoded`: each step's own list status sits at the far right of the
row for a viewer holding `self.list` (none for a guest, none for a step not
on the list), tinted by status, and the importance chips are tinted too —
the scoped exception to colour rule 5 in
[design-system.md](../design-system.md#rules).

The hub tab uses `components/tracker/OrderSection.jsx`: lists for the
scope, chips for 2–6 lists (select above 6) drawn on two rows, **Custom**
above **Built-in**, each under its own label and dropped when it would be
empty, inline guide capped at 10 steps
with a "see full" link, its status and importance chips in ink. It has no
button that adds a built-in order: those come from the Built-in orders part of
the Sync and every save.
Editing happens only on the admin `/orders` page.
