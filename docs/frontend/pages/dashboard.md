# Index (dashboard) — `/`

Last verified: 2027-01-01

Behaviour: [P4](../../business-logic/P4-reading-pages.md#dashboard-home-page-what-each-viewer-sees), [P4](../../business-logic/P4-reading-pages.md#dashboard-type-filter-view-progress-stepper).

File `pages/public/Index.jsx`.

**Who sees what.** The page differs per viewer
([viewers.md](../../viewers.md#dashboard)), and every choice is a permission,
never a role name, made in `components/dashboard/dashboardSections.js`.
Nothing is chosen until `/api/auth/me` has answered, because before it every
viewer looks like a guest.

| Part | Asks | Who that is, as seeded |
|---|---|---|
| The admin's own page (`AdminDashboard`), **instead of** everything below | `has("admin.authz")` and none of `LIBRARY_MEDIA_TYPE_PERMISSIONS`, the Library tab's own question | admin |
| Tracker: My Schedule, Coming Next, Followed orders, the type filter bar, Pinged, Watching, Reading, Playing | `has("self.list")` | super, user |
| Summary (`DashboardSummary`) above Announcements | `has("self.list") && has("manage.requests")` | super |
| Libraries (`#libraries`, `LibraryLinks`) | `!has("self.list")`, and at least one library row visible | guest, shared |
| Recently added (`#recent`, `RecentlyAdded`) | `!has("self.list") && has("view.random_picker")` | shared |

Announcements and the Broadcast schedule are drawn for every viewer of the
catalogue dashboard - Announcements only while one is posted: with none, the
division and its TOC row are left out entirely. The tracker is built from the
viewer's own statuses and progress, so `self.list` decides it rather than a
`view.*` key.

**The summary** reads `GET /api/dashboard/summary` and is fetched only for a
viewer it is drawn for. It says, in a few words each, how many registrations
wait and how many requests and reports are open, and **draws nothing when
both are zero**. Open requests link to `/request-inbox`. Registrations link
to `/system` (its Pending registrations panel) for a viewer holding
`admin.authz`; for anyone else — super — they read "waiting for the admin to
approve", unlinked, since `/system` would not show that viewer the panel.

**The library links** are the nav's own Library and Restricted rows
(`useLibraryLinks()` asks `visibleSections`, as `Nav.jsx` does), so the
dashboard and the header never disagree about which libraries a viewer may
open. They are drawn in one slip as labelled rows (`LIBRARY_ROWS`):

1. **Groups** — Collection, Franchise, Series, then the entity libraries
   the viewer may open (Studio, Publisher, Person, Character).
2. A hairline rule: what follows is the media tier.
3. **Watch** — Anime, Anime Movie, Movie, TV Show, Cartoon, Hentai.
4. **Read** — Manga, Book, Comic, H-Comic.
5. **Play** — Game, H-Game.

A gated type is drawn only for a session that may see it, last in its
counterpart's row. A row with no link is not drawn, and the rule only
separates a Groups row from media rows that follow it. A library the nav
offers that `LIBRARY_ROWS` does not place fails `Index.perViewer.test.jsx`.

**Recently added** reads `GET /api/dashboard/recent?per_type=12` — the
newest entries of each type the viewer may see, cut per type by the server —
and draws **one section per type**, in the registry's type order, titled with
the type. A type with nothing visible has no section. Each card is a cover and
its name, linking to the entry.

**Anime shows two rows, every other type one**, at every width. A row is as
many cards as the grid has columns — 2, then 3 from `sm`, 4 from `lg`, 6 from
`xl` (`GRID_COLUMNS`) — and the cards past the last full row are hidden, since
a fixed number of cards would leave a ragged last row at every width but one.

**The admin's page** fetches no catalogue at all — the admin's catalogue
reads answer 401. It has an **Overview** — the summary, drawn even when
nothing waits (`manage.requests`), and the five latest pipeline runs from
`GET /api/system/logs` with status and time, linking to the full log on
`/system` (`manage.pipelines`) — and **Announcements & notes**: the
`AnnouncementBoard`, with `AnnouncementEditor` (add, edit, delete) below it
for `manage.announcements`. With none posted the board draws nothing, and the
division is left out unless the viewer holds `manage.announcements`, whose
editor then stands alone under the heading. Each part asks its own key, so a role edited on
`/roles` keeps only the parts it may read.

**Data.** Everyone loads the anime list, the announcements and
`/api/seasonal/current-season`; the Broadcast schedule reads the anime list
and the current season alone. A member also loads `franchise`,
`tv-show`, `cartoon`, `manga`, `book`, `comic` and `game` for the tracker
divisions, plus `anime-movie` and `movie` for Coming Next. The
page's loading/error gate covers the anime list and, for a member, the seven
tracker lists; announcements, the current season, the two Coming Next lists,
the summary and recently added stay out of it so a failure there never blanks
the dashboard. The summary and recently added each show their own
error in place.

## Type filter and view

One `TypeFilterBar` sits above the Pinged division and is the sticky header
for Pinged, Watching, Reading and Playing together. Announcements and Schedule
above it keep their own sticky division headers. The tracker division titles
do **not** pin; their sub-section headers (Active watching, Passive reading,
…) pin below the bar.

The type filter is single-select: All / Anime / Anime Movie / Movie / TV Show
/ Cartoon / Manga / Book / Comic / Game. What a pick does, and where a click
scrolls, is in
[P4](../../business-logic/P4-reading-pages.md#dashboard-type-filter-view-progress-stepper).
A division that cannot hold the type is **not rendered at all**, nor its TOC
rows (`DIVISION_TYPES`), so picking Game leaves Pinged and Playing. The block the bar heads is at least a screen tall, so
a filter that leaves little below Pinged still has room to scroll there. The
Cards / List toggle does not scroll.

**Card or list**: the same bar carries a **View** toggle (Cards / List) at its
right end. It is one setting for the whole dashboard, kept per browser in
`localStorage` (`lib/dashboardView.js`), never server-side. In list view a
section renders one `DashboardTable` holding every type it contains, instead
of tiles grouped by type: Type is a column, so the per-type sub-headings would
say the same thing twice. The columns are Title, Type, Status, Rating and
Progress; each row's Progress carries its own unit (`ep`, `ch`, `vol`, `iss`,
`h`) because the types do not measure the same thing. List view has **no
stepper** — tracking stays in card view and on the entry page. A table too
wide for the screen scrolls sideways inside itself.

## Divisions

On `xl:` screens a sticky table of contents tracks the active section at the
right; below `xl` the same divisions are an unpinned bar of chips above the
first one, since the division headers and the filter bar already pin under the
nav ([table-of-contents.md](../components/table-of-contents.md#in-page-table-of-contents)).

| Anchor | Division | What it shows |
|---|---|---|
| `#announcements` | Announcement & Notes | Headed with the number posted. `AnnouncementBoard` (`components/info/`) cards; a clipped body expands into `AnnouncementModal`. Read-only on the catalogue dashboard; written on `/system` and on the admin's own page. |
| `#schedule` | Weekly Schedule | My Schedule, Broadcast Schedule, Coming next, Followed orders - see [below](#weekly-schedule) |
| `#libraries` | Libraries | viewers without a list (guest, shared): see "The library links" above. Not drawn when there are none. |
| `#recent` | Recently added | `view.random_picker` without a list (shared): one section per visible type, newest first — anime two rows, every other type one. |
| `#pinged` | Pinged (Watching · Reading · Playing) | members only; see [below](#pinged) |
| `#watching` | Watching (Anime · Anime Movie · Movie · TV Show · Cartoon) | members only, like Reading and Playing. `watching-active` Active Watching, `watching-passive` Passive Watching, `watching-paused` Paused, by `watching_status`; each groups by type, sorted by rating weight (S…F, unrated last) |
| `#reading` | Reading (Manga · Book · Comics) | `reading-active`, `reading-passive`, `reading-paused`, by `reading_status` |
| `#playing` | Playing (Game) | `playing-active`, `playing-passive`, `playing-anytime`, `playing-paused`, by `playing_status`; one media type, so no per-type grouping. Playtime is read-only for everyone |

### Weekly Schedule

Every block counts its entries in its own title — **My Schedule (n)** — and
draws nothing else at the right but a collapse toggle. These are the page's
only heading counts: the days, and Coming Next's seasons, sub-sections and
types, carry none, and every other division and section on the dashboard is
headed by its title alone.

- **My Schedule** (`my_watch_day`; members only) and **Broadcast Schedule**
  (`broadcast_day` + `broadcast_time`, collapsed by default). Which anime each
  holds is `lib/weeklySchedule.js`
  ([P4](../../business-logic/P4-reading-pages.md#dashboard-home-page-what-each-viewer-sees)),
  with the season and "not out yet" read as in
  [Coming Next](#coming-next). Only anime feed the schedule today. Sunday first,
  today highlighted and scrolled into the first visible column whenever a grid
  is drawn, entries sorted by `HH:MM` then name.
- **Coming next (n)** (`schedule-coming`), collapsed by default, only with
  `self.list` - see [Coming Next](#coming-next).
- **Followed orders (n)** (`schedule-follows`), gated and collapsed the same
  way: one row per followed order with its group, `done / total`, every step
  in progress and the step up next
  ([following.md](../../systems/orders/following.md#what-is-next)).

### Pinged

Every entry the viewer has pinned (`is_pinged`), whatever its status, in three
**soft sections** — Watching, Reading, Playing — each an eyebrow.
A soft section keeps its division's order and follows
the type filter; one with no pins is not drawn, and with none at all the
division says so. The soft sections are not anchors: the contents lists Pinged
alone. The cards are each type's own dashboard card, steppers included, and
list view draws one table per soft section. A pinned entry is still drawn in
its own division as well.

### The cards

**The chips.** No card names its type beside or over the
cover; the type is the first chip on the row under the title. `DashboardCard`
leads with an anime's airing type (`TV` when unset; TV shows, cartoons, manga
and films have none), then the status. `GameDashboardCard` leads with
`game_type` (Base Game, DLC, …), then the ownership only when it is not
**Owned** - Owned is the usual case - then the completion level.
`BookDashboardCard` leads with the book's `type` (輕小說, 小說, …), then its
serialization status; the region is not shown. `ComicDashboardCard` shows
`comic_type` alone. The line under a game card's title names its franchise alone: the
hours estimate is already the playtime row's denominator.

**A film's card** has no stepper - there is no episode to count - and shows
**Paused at** (`time_fin`, a dash when unset) and its **Runtime** in hours and
minutes (`2hr 50min`) instead; in list view its progress cell reads
`at <time_fin>`, or the runtime.

### Coming Next

What the viewer is waiting on or has planned, in two separate blocks that
never share an entry (`components/tracker/ComingNext.jsx`, rules in
`lib/comingNext.js`):

1. **This season · not yet out** — the current season's entries that have not
   aired or released yet. The current season is the admin-set
   `system_configs.current_season`, or the calendar's while none is set.
2. **Next season** — every entry of the season after it.

Each block has the same two sub-sections, each grouped by media type (Anime,
Anime Movie, Movie, TV Show, Cartoon, Game; a type with nothing is omitted) and
sorted by release date:

- **Watch when airs / released** — `Watch When Airs`, `Watch When Released`
  (the film types' spelling of it), and `Play When Released` for games.
- **Planned to** — `Plan to Watch`, and `Plan to Play` for games.

"Not out yet" (`isUnreleased`) reads each type's own status, else the primary
release date; the rule per type is the table in
[following.md](../../systems/orders/following.md#what-is-next). Future Releases
and the Plan page's **Plan to do** read it through the same `isUnreleased`.

An entry's season is its `release_season` plus the season year of its
`release_date_jp` for anime (the next year for a `WIN` dated December), and
for every other type the calendar quarter of its primary release date
(`primaryReleaseValue` in `lib/releaseDate.js`: anime and anime movies prefer
the Japanese date, movies the Taiwan one). A date with only a year has no
season, so that entry is left out. Reading types have no "when released"
status and are not included; gated types are not shown on the dashboard.

## Progress steppers

**The steppers are the viewer's own** (`canTrack`, which is
`has("self.list")`, not `isAdmin`): −/input/+, by the rules in
[components](../components/layout-and-cards.md) (`ProgressInput`) and
[R7](../../business-logic/R07-counts-and-totals.md#fractional-counts). A viewer
without a list sees a read-only counter.

A step shows on the card at once and is saved to the caller's own row with
`PUT /api/me/list/{id}`. The card then takes the saved row, whose status may
have moved, since reaching the total finishes it; on failure the previous
value comes back with the toast "Network error. Progress reverted.". A detail
page opened next reads the new count, and a save that finished the row also
refetches the type's library lists, which carry the work's own status
(Finished Airing, 完結) when an editor's finish set it. The seasonal pages'
steppers settle the same way.

Quick steps on one media entry are sent one at a time, in click order
(`api/listWriteQueue.js`), and only the last one's answer is applied, so the
card never falls back to an earlier count.

| Handler | Body to `PUT /api/me/list/{id}` |
|---|---|
| `handleEpChange` (anime, TV show, cartoon) | `{ ep_fin }` |
| `handleChChange` (manga) | `{ ch_fin }` |
| `handleBookProgressChange` | any of `{ vol_fin | ch_fin | arc_fin }` (the card picks by `progress_display`: `vol_tw`, `vol_original`, `arc_ch`, `ch`) |
| `handleComicProgressChange` | `{ issue_fin }` |

A typed count below 0 or above the total the card displays is refused before
anything is sent, with an error toast in the server's words: "Episodes
watched (13) is above the episode total (12).", "Volumes read (15) is above
the TW volume total (12).", "Issues read cannot be below 0."
(`countRefusal`, `lib/progressLimit.js`).
