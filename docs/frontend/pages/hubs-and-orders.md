# Hubs and orders

Last verified: 2027-01-02

## Hubs — `/franchise/:id`, `/series/:id`, `/collection/:id`

Behaviour: [P4](../../business-logic/P4-reading-pages/entries-and-groups.md#franchise-series-and-collection-pages).

Files `pages/detail/FranchisePage.jsx`, `SeriesPage.jsx`, `CollectionPage.jsx`
(thin wrappers `Franchise.jsx`, `Series.jsx`, `Collection.jsx`), with the
shared chrome in `components/hub/`. The breadcrumb row carries **Report a
problem** beside the **待補充** badge; the admin-only dashed strip has **Edit**
(`/modify?id=…`) at its left end; the hero cover carries the rating stamp and
crops a borrowed cover at its entry's focal point. Each section is a slip
titled with the list and its count.

### What each hub loads

Beside the group itself, its parent and its plan marks
(`/api/plan-next/?scope=franchise`, or `?scope=series&kind=rewatch`):

- **Franchise**: its series, and the anime, anime-movie, movie, tv-show,
  cartoon, manga, book, comic and game lists by `?franchise_id=`. The h-comic,
  hentai and h-game lists only when `franchise_type` names a type of the
  restricted family (`H-Comic`, `Hentai` or `H-Game`, `inFranchiseFamily`).
- **Series**: the same lists by `?series_id=`, except anime-movie, which has
  no series. H-comic only for a session that can see the type; h-game and
  hentai likewise, and only when the parent franchise's `franchise_type` names
  a type of the restricted family.
- **Collection**: its franchises (`/api/franchise/?collection_id=`) and eight
  entry lists for covers only - game is not among them.

**Hero cover.** The franchise and series hubs hand every list they loaded to
`getFranchiseCover` / `getSeriesCover`. A group whose `cover_entry_id` points
at a type left out of the list falls back to the placeholder in silence.

### Hero

`my_rating` and "{x} Expectation" are the viewer's own, drawn only for a
holder of `self.list` on every hub.

- **Franchise**: `TierBadge` with `franchise_type`, the names, the rating and
  expectation; the eyebrow "Franchise · {types} · {n} entries", with no
  completion percentage; a row with the parent collection link when there is
  one and "Series {n}" when there are any; "Plan Next: {type} ({bucket})" and
  "To Redo · {type}" (the rewatch mark is called **To Redo** on the franchise
  hub only); the completed / total count on the cover's footer.
- **Series**: the same shape with `series_expectation`, the "To Rewatch /
  Reread / Replay" chips and the parent franchise link.
- **Collection**: the eyebrow "Collection", the names and the rating. No
  franchise count and no expectation chip; the expectation is edited in
  Personal Status.

**Content labels.** The group's OWN labels as `ContentLabelChips`, with a note
of what they hide: a franchise's its series and entries, a series' its
entries, a collection's every franchise, series and entry in it. No row when
it carries none.

### Personal Status

Under the header on a wide screen. Below `lg` it sits to the right of the small
cover, Expectation under Overall rating, and the header is above both
([Detail page columns](../design-system.md#detail-page-columns)).

For a holder of `self.list`, the viewer's own:

- **Overall Rating** and **Expectation** selects on all three
  (`PUT /api/me/ratings/{franchise|series|collection}/{id}`).
- **Plan Next**, franchise only (`SizeGroupControls`): a tick per type that
  adds or removes the viewer's mark, and beside it the effective size group -
  text for a member, the derived/manual select (PATCH `size_group_manual`) for
  an editor. One row per type the `franchise_type` offers, that the franchise
  holds entries for, and that `scopesFor("next", type)` allows at franchise
  scope; the whole field is absent when none qualifies.
- **To Redo** on a franchise, **To Rewatch / Reread / Replay** on a series
  (`PlanKindToggles`). A series has no size groups.

Plan toggles call `POST /api/plan-next/` `{ media_type, scope, kind, target_id }`
(409 tolerated) and `DELETE /api/plan-next/target?scope=&media_type=&kind=&target_id=`
(404 tolerated).

### Related groups

**Related franchises** on a franchise and **Related series** on a series
(`RelatedRecords`) sit under the hero: each related group as a link with this
group's remark. An admin edits the list in place; a reader sees the box only
when something is related. A collection has none.

While editing a franchise's list, every franchise on it offers an **Also
related to** tick for each other franchise on it, so a pair is related or
unrelated in the same save. There is one tick per pair, shown alike on both of
its rows: all ticked on a franchise added in this edit, and on one already
there ticked where the two are related now. The studio and publisher pages'
**Related companies** box does the same.

### Tabs

- **Media**, on a franchise and a series, each tab with its entry count: Anime,
  Anime Movies, Manga, Book, Comic, Movies, TV Shows, Cartoons, Game (by
  `release_date`, oldest first), then H-Comic, H-Game and Hentai (each by
  `series_number`, then release date).
    - Franchise: a tab shows when `franchise_type` allows it *and* its list is
      non-empty; the three gated tabs are each allowed by any type of the
      restricted family.
    - Series: by non-empty list only.
- **Members**, on a collection: its Franchises as `FranchiseCard`s, sorted
  `title` (default), `my_rating` or `expectation` through `compareGroups`, the
  last two only with `self.list`.
- **Extras**: Characters (franchise and series, only with `view.character`),
  Order, Relations and Notes. On a series the Relations tab gives an admin
  "Edit relations" → `/relations?owner=series:{id}`.

The hero's entry total and completion bar are taken over every listed media
tab: an entry counts as completed when its own type's status field
(`MEDIA_CONFIG[type].statusField` — `watching_status`, `reading_status` or
`playing_status`) holds one of `COMPLETED_STATUSES`. The tab row, the counts
and the totals come from one list (`buildMediaTabs`, `lib/mediaTabs.js`), so a
tab is never shown without being counted.

**Media tabs.** Both hubs draw every media tab with one
`components/hub/BelongingTab.jsx`, fed by the per-type table in
`lib/hubTabs.js`. A tab's filters survive switching away and back. Cards are
`MediaCard`, the same card the libraries draw.

The strip opens with the shared `SortControl` and its direction button. Every
sort falls back to the type's title order; the dates and the title run low to
high and every score high to low until reversed; My rating is offered only
with `self.list`. A franchise's tabs can be grouped by series: on by default
for Anime, Comic, Movies, TV Shows and Cartoons, off for Manga and Book, and
not offered on the rest. Each strip ends with "Clear all", which resets that tab's filters, not its sort or
grouping.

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
| Book | title, my rating, MAL, release date, end date | 小說, see below | type (`type`) top-left on the cover, opposite the rating stamp; no serialization status and no region tag; the version chip, the year range and the MAL score below the title |
| Comic | franchise hub: release date, title, my rating; series hub: title, my rating, release date, end date | franchise hub: comic type, era; series hub: serialization | comic type top-left on the cover, the rating stamp, the EN name, the release year alone at the meta line's left, then the tracker - nothing else (no CN name, volume label, era, events or platform icons) |
| TV Show | release date, title, my rating, IMDb | none | region top-left, IMDb right of the release date as the show's rating with the season's episode average in brackets ("9.5 (avg 9.4)"; the entry's own score alone when there is no show rating), no airing status |
| Cartoon | release date, title, my rating, IMDb | airing type | IMDb right of the release date, as on a TV show |
| Game | release date, title, my rating, Metacritic, Metacritic user, hours played | completion level **instead of** Completed, and game type, see below | game type top-left on the cover, release date above the play-hours row, Metacritic and Metacritic user stacked on the right |
| H-Game | release date, title, my rating | as Game | game type top-left, release date in place of the play-style line; no Metacritic (no such columns) |

- **小說** is All / Yes / No: Yes is `type` 輕小說, 小說 or 網路小說; No is
  anything else, untyped included.
- **Completion level**: Main Story, Main + Extras, Completionist, Post-game,
  Not completed (`completion_level` empty). The game type chips are the types
  the list holds, in vocabulary order.

The extras render `HubCharacters` (below), `OrderSection` (see
[The hub's Order tab](#the-hubs-order-tab)), a read-only `RelationGraph`, and
`{Tier}Notes`, where the group's 備註 remarks are written and read like every
other list section.

### Characters tab

`components/hub/HubCharacters.jsx` lists the characters cast on the tier's
entries - characters, not the cast: each character once, however many entries
it is cast on, with its own picture and overall `role`, plus one dashed card
for each of its identities cast on those entries. It asks
`GET /api/character/?franchise_id=` (or `?series_id=`), which counts only
castings on entries the viewer may see.

- **Groups** (`characterCardsByRole`): Main, Core, Important Supporting,
  Supporting, Other, then No role; by name within each, an identity right
  after its character.
- **Filters**: kind chips **Character** (on by default) and **Identity**,
  gender chips **男**, **女** and **其他** (anything but 男 and 女, unset
  included; an identity is judged by its displayed gender). Chips are
  multi-select with no "All" chip — within a row, all on and all off both mean
  no restriction. "Clear all" turns every chip off. Group counts follow the
  filters and an emptied group is hidden.
- **Sort**, inside each role group: **Name** (default), and for a holder of
  `self.list` **My rating** (S first, unrated last; an identity carries its
  character's rating), with the direction button.

It is offered to every viewer holding `view.character`; an empty tier says so.
Without the key the tab is not in the row and `/api/character/`, which would
answer 401, is not asked.

## OrderPage — `/order/:publicId`

Behaviour: [P4](../../business-logic/P4-reading-pages/entries-and-groups.md#orders-reading-and-following).

File `pages/detail/OrderPage.jsx`. It reads `GET /api/order/lists/{id}`
(404 → "Order not found."), the owner — whichever of collection, franchise or
series the order names — and the owner's other orders. From top to bottom:

- The breadcrumb, "Collection / Franchise / Series" and the owner's link.
- **The scope as type pills** (`MediaTypeFilter`). A cross-type order reads
  "Cross-type", then **All** and one toggle pill per type in the order. Picking
  a type narrows the guide to that type's steps; picking it again or **All**
  restores every step. A part keeps its box for whatever steps of the type it
  holds. A single-type order reads "Single-type" and one static pill. The pick
  lasts for the page view only and resets when another order opens.
- The name, with badges: `list_type`, most-recommended, Default, "{n} steps".
- **Admin only**: the dashed strip with **Edit this order**, to `/orders`.
- `FollowOrderButton`, with the follow's importance picker.
- **The guide** (`OrderGuide`): the list's remark, part boxes, and the filter
  All / Hide optional / Essentials only.
- "Other orders for {owner}".

**For a viewer who follows the order**, every step has a **Skip** /
**Skipped** toggle, a skipped step's row is dimmed, and the filter strip adds
**Hide skipped (n)**. Under Hide skipped and under a type pick every step
keeps its number from the whole order. **Clear all** ends the strip while any
filter is on — the type pick, the importance filter or Hide skipped — and
resets all three.

The guide is drawn `colourCoded`: each step's own list status sits at the far
right of the row for a viewer holding `self.list` (none for a step not on the
list), tinted by status, and the importance chips are tinted too — the scoped
exception to colour rule 5 in [design-system.md](../design-system.md#rules).

### The hub's Order tab

`components/tracker/OrderSection.jsx`: the group's orders as chips on two rows,
**Custom** above **Built-in**, a row with no order left out, or a select above
six orders; the guide inline, capped at 10 steps with a link to the full page, its
status and importance chips in ink. The rest of the order screens, the editor
included, are in
[systems/orders/api-and-ui.md](../../systems/orders/api-and-ui.md#ui).
Built-in orders have no add button: they come from the Built-in orders part of
the Sync and from every save. Editing happens only on the admin `/orders` page.
