# Index (dashboard) — `/`

Last verified: 2026-12-16

Behaviour: [P4](../../business-logic/P4-reading-pages.md#dashboard-home-page-what-each-viewer-sees), [P4](../../business-logic/P4-reading-pages.md#dashboard-type-filter-view-progress-stepper).

File `pages/public/Index.jsx`.

**Who sees what.** The page differs per viewer
([viewers.md](../../viewers.md#dashboard)), and every choice is a permission,
never a role name, made in `components/dashboard/dashboardSections.js`.
Nothing is chosen until `/api/auth/me` has answered — the page shows its
loading state until then, because before it every viewer looks like a guest.

| Part | Asks | Who that is, as seeded |
|---|---|---|
| The admin's own page (`AdminDashboard`), **instead of** everything below | `has("admin.authz")` and none of `LIBRARY_MEDIA_TYPE_PERMISSIONS`, the Library tab's own question | admin |
| Tracker: My Schedule, Coming Next, Followed orders, the type filter bar, Pinged, Watching, Reading, Playing | `has("self.list")` | super, user |
| Summary (`DashboardSummary`) above Announcements | `has("self.list") && has("manage.requests")` | super |
| Libraries (`#libraries`, `LibraryLinks`) | `!has("self.list")`, and at least one library row visible | guest, shared |
| Recently added (`#recent`, `RecentlyAdded`) | `!has("self.list") && has("view.random_picker")` | shared |

Announcements and the Broadcast schedule are drawn for every viewer of the
catalogue dashboard - Announcements only while one is posted: with none, the
division and its TOC row are left out entirely. The tracker is built from the viewer's own statuses and
progress, and its controls write the viewer's own rows, so it is a member's
list, not catalogue, and `self.list` decides it rather than a `view.*` key.
The TOC and the scroll-spy cover only the parts drawn.

**The summary** reads `GET /api/dashboard/summary` and is fetched only for a
viewer it is drawn for. It says, in a few words each, how many registrations
wait and how many requests and reports are open, and **draws nothing when
both are zero**. Open requests link to `/request-inbox`. Registrations link
to `/system` (its Pending registrations panel) for a viewer holding
`admin.authz`; for anyone else — super — they read "waiting for the admin to
approve", unlinked, since `/system` would not show that viewer the panel.

**The library links** are the nav's own Library and Restricted rows:
`useLibraryLinks()` calls `visibleSections(NAV_SECTIONS, has, canSeeGatedType,
hasFeature)` exactly as `Nav.jsx` does and keeps those two sections, so the
dashboard and the header never disagree about which libraries a viewer may
open. They are drawn in one slip, not in the nav's columns, as labelled rows
(`LIBRARY_ROWS`, laid out by `libraryLinkRows`), each label an eyebrow:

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
newest entries of each type the viewer may see, already narrowed and cut per
type by the server — and draws **one section per type**, in the registry's
type order (`MEDIA_TYPES`), titled with the type. A type with nothing
visible has no section. Each card is a cover (`thumbUrl`, `focusStyle`) and
its name, linking through `entityPath`.

**Anime shows two rows, every other type one.** A row is as many cards as
the grid has columns at that width — 2, then 3 from `sm`, 4 from `lg`, 6
from `xl` (`GRID_COLUMNS`) — so a section is always whole rows: anime 4 / 6
/ 8 / 12 cards, every other type 2 / 3 / 4 / 6. The page asks for enough for
the widest grid (12, anime's two rows of six), keeps six of every other type,
and `cardVisibility(index, rows)` hides the cards past the last full row at
each narrower width. Counting a fixed number of cards would leave a ragged
last row at every width but one.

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

**Data** (the catalogue dashboard; the admin's page reads only what is listed
above): `useMediaList("anime")` and
`useApiQuery(["announcements"], "/api/announcements/")` for everyone — the
Broadcast schedule reads the anime list alone. For a member it also loads
`franchise`, `tv-show`, `cartoon`, `manga`, `book`, `comic` and `game` (all
`LIST_OPTIONS`), which only the tracker divisions read, plus `anime-movie`,
`movie` and `/api/seasonal/current-season` for Coming Next. The combined
loading/error gate covers the anime list and, for a member, the seven tracker
lists; announcements, the three Coming Next queries, the summary and
recently added stay out of it so a failure there never blanks the dashboard.
The summary and recently added each show their own error in place.

**Type filter and view**: one `TypeFilterBar` sits above the Pinged
division and is the sticky header for Pinged, Watching, Reading and Playing
together — it pins below the nav from where Pinged starts to where Playing
ends, and Announcements and Schedule above it keep their own sticky division
headers. The tracker division titles (Pinged, Watching, Reading, Playing) do
**not** pin;
their sub-section headers (Active watching, Passive reading, …) pin below the
bar, which reports its measured height so they stack under it.

The bar's type filter is single-select over `MEDIA_TYPES` (All / Anime / Anime
Movie / Movie / TV Show / Cartoon / Manga / Book / Comic / Game); clicking the active type again
returns to All. Picking a type does two things: each section shows only that
type's entries, and every division that cannot hold the type is **not
rendered at all** (`DIVISION_TYPES`: Pinged holds every type, Watching holds `WATCHING_TYPES`, Anime ·
Anime Movie · Movie · TV Show · Cartoon,
Reading holds Manga · Book · Comic, Playing holds Game). So picking Game
leaves Pinged and Playing. The TOC drops the links of hidden divisions with them.

Every click on the type filter scrolls to Pinged, whichever button it is - All
and the type already picked included - and whether or not anything is pinned.
The block the filter bar heads is at least a screen tall, so a filter that
leaves little below Pinged still has room to scroll there. The Cards / List
toggle does not scroll.

**Card or list**: the same bar carries a **View** toggle (Cards / List) at its
right end. It is one setting for the whole dashboard and it persists per browser in
`localStorage` through `lib/dashboardView.js`, never server-side. In list view
a section renders one `DashboardTable` holding every type it contains, instead
of a grid of tiles grouped by type: Type is a column, so the per-type
sub-headings would say the same thing twice. The columns are Title, Type,
Status, Rating and Progress; each row's Progress carries its own unit (`ep`,
`ch`, `vol`, `iss`, `h`) because the types do not measure the same thing. List
view has **no stepper** — tracking stays in card view and on the entry page.
The table scrolls sideways inside its own wrapper below ~640px so the page
itself never does.

**Layout** (an `xl:`-only sticky TOC on the right, as on the detail pages, the shared `TableOfContents`
with `useScrollSpy` - see
[frontend/components/table-of-contents.md](../components/table-of-contents.md#in-page-table-of-contents) - tracks the active
section with a threshold at the bottom of whatever sticky header covers it —
the division header for Announcements and Schedule, the filter bar for the
tracker divisions. Below `xl` the same divisions are a `ContentsBar` of chips
above the first division, main rows only and not pinned, since the division
headers and the filter bar already pin under the nav):

| Anchor | Division | What it shows |
|---|---|---|
| `#announcements` | Announcement & Notes | Headed with the number posted. `AnnouncementBoard` cards (`components/info/AnnouncementBoard.jsx`); a clipped body expands into `AnnouncementModal`. Read-only on the catalogue dashboard; written on `/system` and on the admin's own page. |
| `#schedule` | Weekly Schedule | The division header is the title alone. Every block in it counts its entries in its own title — **My Schedule (n)** — and draws nothing else at the right but the collapse toggle. Two `WeeklySchedule` blocks: **My Schedule** (`my_watch_day`, anime with `airing_status === "Airing"`; members only) and **Broadcast Schedule** (`broadcast_day` + `broadcast_time`, collapsible, collapsed by default). Only anime feed the schedule today. Sunday-first (`config/weekdays.js`), today highlighted and scrolled into the first visible column whenever a grid is drawn (on load, and on expanding a collapsed one), entries sort by `HH:MM` then name. Under them, **Coming next (n)** (`schedule-coming`, `components/tracker/ComingNext.jsx`), collapsed by default and drawn only for a viewer holding `self.list` — see below. Directly under it, **Followed orders (n)** (`schedule-follows`, `components/tracker/FollowedOrders.jsx`), gated and collapsed the same way: one row per followed order with its group, `done / total`, every step in progress and the step up next - the first pending, unskipped step at or above the follow's importance; when it is not released yet it carries a **Not released** chip, followed by the next released step or "No released entry ahead." — see [systems/orders/following.md](../../systems/orders/following.md#what-is-next). |
| `#libraries` | Libraries | viewers without a list (guest, shared): one link per Library and Restricted nav row the viewer is shown, in rows — Groups, a rule, then Watch, Read and Play (see "The library links" above). Not drawn when there are none. |
| `#recent` | Recently added | `view.random_picker` without a list (shared): one section per visible type, newest first — anime two rows, every other type one. |
| `#pinged` | Pinged (Watching · Reading · Playing) | members only. Every entry the viewer has pinned (`is_pinged`), whatever its status, grouped into three **soft sections** — Watching, Reading, Playing — each an eyebrow on a dotted rule (`Watching · 3`), the way a type eyebrow groups a sub-section's cards. A soft section reads its division's own sorted, filtered list, so its pins keep that division's order and follow the type filter; one with no pins is not drawn, and with none at all the division says so. The soft sections are not anchors: the contents lists Pinged alone. The cards are each type's own dashboard card (a local `TrackerCard` picks it), steppers included, and list view draws one `DashboardTable` per soft section. A pinned entry is still drawn in its own division as well. |
| `#watching` | Watching (Anime · Anime Movie · Movie · TV Show · Cartoon) | members only, like Reading and Playing and the filter bar above them. Sections `watching-active` Active Watching, `watching-passive` Passive Watching, `watching-paused` Paused, by `watching_status`. Each groups Anime → Anime Movie → Movie → TV Show → Cartoon, sorted by rating weight (S…F, unrated last), rendering `DashboardCard`. A film's card has no stepper - there is no episode to count - and shows **Paused at** (`time_fin`, a dash when unset) and its **Runtime** (`length_min`, in hours and minutes - `2hr 50min` - through `formatLength`) instead; in list view its progress cell reads `at <time_fin>`, or the runtime. The two film lists are the ones Coming Next already fetches for a member, outside the combined loading state, so the films join the division when they arrive. Shown when no type is picked or the picked type is one of its five. |
| `#reading` | Reading (Manga · Book · Comics) | `reading-active`, `reading-passive`, `reading-paused` by `reading_status`. Manga → `DashboardCard`, Book → `BookDashboardCard`, Comic → `ComicDashboardCard`. Shown when no type is picked or the picked type is one of its three. |
| `#playing` | Playing (Game) | `playing-active`, `playing-passive`, `playing-anytime`, `playing-paused` by `playing_status`, rendered by a local `PlayingSection` — simpler than `ReadingSection` because the division holds exactly one media type, so there is no per-type grouping and no progress callback. Cards are `GameDashboardCard`, whose playtime figure is read-only for everyone. Shown when no type is picked or the picked type is Game. |

**The dashboard cards' chips.** No card names its type beside or over the
cover; the type is the first chip on the row under the title. `DashboardCard`
leads with an anime's airing type (`TV` when unset; TV shows, cartoons, manga
and films have none), then the status. `GameDashboardCard` leads with
`game_type` (Base Game, DLC, …), then the ownership only when it is not
**Owned** - Owned is the usual case - then the completion level.
`BookDashboardCard` leads with the book's `type` (輕小說, 小說, …), then its
serialization status; the region is not shown. `ComicDashboardCard` shows
`comic_type` alone. The line under a game card's title names its franchise alone: the
hours estimate is already the playtime row's denominator.

**Coming Next** shows what the viewer is waiting on or has planned, in two
separate blocks that never share an entry:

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

"Not out yet" (`isUnreleased`) reads each type's own status: an airing
type's `airing_status` of `Not Yet Aired`, a movie's or an anime movie's
`release_status` of `Not Released`, or a game's `release_status` of
`Unreleased`; any other set status means it is out. An entry with
no status falls back to its primary release date lying after today, a date
missing its day or month counting from the first of that period; an undated
one counts as out. Future Releases and the Plan page's **Plan to do** read
"not out yet" through the same `isUnreleased`.

An entry's season is its `release_season` plus the season year of its
`release_date_jp` for anime (`animeSeasonYear`: the next year for a `WIN` dated
December), and for every other type the calendar quarter of its primary
release date (`primaryReleaseValue` in `lib/releaseDate.js`, mirroring
`RELEASE_PRIORITY`: anime and anime movies prefer the Japanese date, movies
the Taiwan one). A date with only a year has no season, so that entry is left out.
Reading types have no "when released" status and are not included; gated
types are not shown on the dashboard. The selection lives in
`lib/comingNext.js`. Guests never see the section: statuses are the viewer's
own, so a guest's would always be empty.

**The steppers are the viewer's own** (cards read `canTrack`, which is
`has("self.list")`, not `isAdmin`): −/input/+ progress steppers. A typed
count saves on blur or Enter and Escape reverts it, a fraction included;
− and + save at once, going to the next whole number in that direction and
stopping at the total (`ProgressInput` and `lib/progressStep.js`, see
[components.md](../components.md)). A viewer without a list sees a read-only
counter.

**Optimistic handlers.** Each handler patches every `["media-list", type]`
cache with `queryClient.setQueriesData`, writes the caller's own row through
`putMyListRow` (`api/myList.js`, `PUT /api/me/list/{id}`), folds the saved row
back in with `foldListRow` (`lib/listRowFold.js`, which recomputes anime's
`cum_ep_fin = ep_previous + ep_fin`) - its status may have moved, since
reaching the total finishes it - and on failure restores the previous value
and toasts "Network error. Progress reverted.". Every save marks the type's
`["media-item", type]` caches stale without refetching an open one
(`refreshAfterListSave`), so a detail page opened next reads the new count;
a save that finished the row also refetches the type's library lists, which
carry the work's own status (Finished Airing, 完結) when an editor's finish
set it. The seasonal pages' steppers settle the same way
(`settleListSave`), re-reading the media entry itself on a finish because
they hold their rows in local state. Quick steps on one media entry are sent
one at a time, in click order (`api/listWriteQueue.js`), and only the last
one's answer is applied: an earlier answer or failure is skipped while a later
write is still to come, so the card never falls back to an earlier count. All
four handlers share `saveProgress`:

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
