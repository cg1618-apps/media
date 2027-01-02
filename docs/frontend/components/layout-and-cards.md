# Components: layout, cards and trackers

Last verified: 2027-01-02

## `components/layout`

**The page frame**

| Component | What it is for |
|---|---|
| `Layout` | The shell: nav, outlet, footer, toast, scroll buttons |
| `Nav`, `NavSearch` | The nav bar and the universal search box ([Navigation](../pages/navigation.md)) |
| `ProtectedRoute` | A route's gate: `permission`, `anyPermission`, `gatedType` |
| `Toast`, `MediaLoadingState` | The toast, and a page's loading state |
| `AdminTabBar` | The Add / Modify / Delete / Form Defaults tab bar |
| `AdminActions` | Every detail page's admin strip: a `start` group at the left end and an optional `end` group at the right, which wraps to its own line on a narrow screen and stays right-aligned. No caption; `className` sets its outer spacing ([Detail pages](../pages/entry-detail.md#detail-pages--typepublicid)) |
| `DetailColumns`, `DetailHeading`, `DetailSide`, `DetailBody` | The columns of every detail page, wide and narrow ([Detail page columns](../design-system.md#detail-page-columns)) |
| `FittedName`, `TierBadge` | A name sized to fit its space; a group's tier badge |
| `TableOfContents`, `ContentsBar`, `DetailContents` | The in-page contents ([In-page table of contents](table-of-contents.md#in-page-table-of-contents)) |

**Lists and libraries**

| Component | What it is for |
|---|---|
| `LibraryLayout` | The search / sort / filters / grid-table scaffold of the twelve media libraries |
| `LibraryToolbar` | The one toolbar row every library draws: search, `SortControl`, the optional Filters button and grid / table `ViewToggle`, then an optional `trailing` node |
| `SortControl` | The one sort control, for any list that sorts: a "Sort" caption outside the select, plain option labels, and a direction button (`aria-label="Reverse order"`) whose icon and title say Ascending or Descending, read off the option's `descending` flag |
| `LibraryTable` | The table every library's list view is. Columns are `{ key, header, render(row, ctx), thClass, tdClass, stopPropagation }`; a row opens `rowPath(row)` or calls `onRowClick(row)` |
| `EntityLibrary` | The whole page of the four entity libraries: title and count, toolbar, filter panel, empty state, grid or table. Each page passes its list, filter defs, search match, sorts, card and columns |
| `entityColumns.jsx` | The entity libraries' columns: `studioColumns`, `publisherColumns`, `personColumns`, `characterColumns`, built from `entityNameColumn` (a small thumbnail and the display name), `entryTypesColumn`, `countColumn` and `myRatingColumn` |
| `libraryColumns.jsx` | Column and sort factories - see [below](#librarycolumnsjsx) |
| `FilterPanel`, `FilterToggleButton` | The chip panel for a list of FilterDefs, and the "Filters" button with its active-chip count ([FilterPanel](config-and-filters.md#filterpanel)) |
| `GroupedEntryPage`, `CollapsibleCardGrid` | A page of entries in groups, and a card grid that folds |

### `libraryColumns.jsx`

- **Columns**: `franchiseColumn`, `airingStatusColumn`, `myRatingColumn`,
  `malRatingColumn`, `imdbRatingColumn` (any IMDb field; TV shows and cartoons
  add one for `imdb_series_rating`), `watchButtonColumn`, `readButtonColumn`,
  `playButtonColumn`, `planFlagColumn`.
- **Sorts**: `myRatingSort` (a factory: each library passes its public score
  sort and its title order, the two tie-breaks), `malRatingSort`,
  `imdbRatingSort`, `imdbSeriesRatingSort` (**IMDb Rating**, the whole show's),
  `imdbAvgRatingSort` (**IMDb AVG Rating**, a TV show's or cartoon's season)
  and `usefulnessSort`.
- The factories that read the viewer's own value - `myRatingColumn`, the three
  status buttons, `planFlagColumn`, `myRatingSort`, `usefulnessSort` - carry
  [the `personal` flag](config-and-filters.md#the-personal-flag) themselves.

## `components/hub`

The franchise, series and collection hubs' chrome, in `HubChrome` and
`HubStates`: `HubShell`, `GRID_CLS`, `Crumbs` (an optional `action` sits at the
row's right-hand end), `AdminStrip` (`AdminActions` with **Edit** at its left
end), `HeroCover`, `Field`, `HubTabs`, `Section`, `SELECT_CLS` and `pillCls`.
`HeroCover` takes `cover`, the `{ url, focus }` a group resolver in
`lib/covers.js` returns.

## `components/cards`

Every card crops its image at the image's focal point
([design rule 9](../design-system.md#rules)).

| Card | What it is for |
|---|---|
| `MediaCard` | One card for all twelve media types - see [MediaCard](#mediacard) |
| `FutureReleaseCard` | A title not released yet - see [FutureReleaseCard](#futurereleasecard) |
| `PlatformIcons` | An entry's available `main` access platforms as their `lib/sourceIcons.js` icons, on `MediaCard`'s poster and `DashboardCard`'s chip row. A row with a url links to it, one without is faded, and a value with no icon is skipped. Regional variants sharing one icon (`Toptoon TW`, `Toptoon KR`) draw it once |
| `CollectionCard`, `FranchiseCard`, `SeriesCard` | Thin wrappers over one `GroupCard` body. Each takes `cover`, a resolved `{ url, focus }`, and draws the viewer's own rating stamp and expectation chip only for a holder of `self.list`. `CollectionCard` adds its member count through `GroupCard`'s `badge` and `children` |
| `CharacterCard` | One card of `lib/characterCards.js`: a character, or one of its identities drawn dashed. Used by the character library, the hubs' Characters tab and `/search` |
| `StaffCard` (`PersonCard`, `StudioCard`, `PublisherCard`) | One shared body for the person, studio and publisher libraries and `/search`'s People & companies tab, carrying the entity's `my_rating` as a `RatingStamp`. The picture is the server-resolved `display_photo_file` or `display_logo_file` with its own focus; a company payload without them falls back to `logo_file` / `logo_focus` |

### MediaCard

Every variant but `future` has one look, shared by the libraries and the hubs'
entry tabs; each type's layout is tabled in
[Hubs](../pages/hubs-and-orders.md#hubs--franchiseid-seriesid-collectionid).
The films, the TV show and the games read `CardMeta`, every other type
`LibraryMeta`.

- **Status button** - for a holder of `self.list` only, chip and all, films
  included. `getCardStatusConfig(type, status)` picks the watch, read or
  **play** axis.
- **Progress line**
  - a game: `hours_played` against `progressEstimate` (`lib/gameHours.js`:
    `hltb_main_extra`, or `hltb_main` when only that is recorded), drawn when at
    least one of the two exists;
  - an h-comic: pages on JP, chapters on KR, nothing without a region
    (`progressFor`);
  - an h-game, which records no playtime: achievements earned against the total,
    only when there is a total;
  - a hentai: episodes, as on a TV show or cartoon. Its meta line is the release
    year and airing status.
- **Outside score** (anime, manga, book, anime movie) - whichever column
  `scoreField` names, `mal_rating` by default, so a library sorted by an AniList
  figure can point every card at `anilist_rating`.
- **`variant="credit"`** is the library card without the tracker: no progress,
  no status button. `CompanyCredits` draws it for each entry a studio or
  publisher is credited on. It reads the credit payload
  (`app/services/domain/credit_cards.py`), titles itself by `display_name`, and
  shows per type (`CREDIT_META`, `CREDIT_CORNER`) the corner label and meta line
  [Studio](../pages/entity-detail.md#studio--studiopublicid) tables. A type not
  listed there reads the library card's meta line.
- **`variant="future"`** is the frame `FutureReleaseCard` fills, through
  `coverBadges` and `meta`.

### FutureReleaseCard

Drawn by the Plan page's future-releases section and by Future Releases, so the
two cannot drift. On the cover: the type at the top left (`futureTypeLabel`:
the airing type on anime, TV show and cartoon, "Movie" on an anime movie, the
type's label on the rest), the viewer's own franchise expectation at the top
right for a holder of `self.list`, and the platform icons at the bottom left.

Under the title, an undated one reading TBD:

| Type | Line |
|---|---|
| Anime | studio |
| Movie, anime movie | exact date and runtime |
| TV show, cartoon, comic, hentai | the date alone (no region) |
| Game, h-game | game type and date |
| Manga | author and illustrator (named once when they are one person), and "Next vol." with its JP and TW dates, or the release date when no volume is announced |
| H-comic | author and illustrator, and the date |
| Book | book type, and its own upcoming date, else its first release |

**Status select** (`FUTURE_STATUS_OPTIONS`, keyed on the status axis). A film
offers Watch When Released where the airing types offer Watch When Airs.

**The bolt** marks a title released. `BOLT_RELEASE` names the column that says
it is still unreleased: `airing_status` for the airing types, `release_status`
for a movie, an anime movie or a game. A type on neither (a book, a manga)
draws no bolt and keeps the status button in place of the select.

- It first asks for the release details the entry is still missing
  (`releaseDetailFields`, `ReleaseDetailsModal`), as the detail page's release
  button does. What was filled in is written with the release: catalogue fields
  through the catalogue PATCH, `my_watch_day` through `/api/me`.
- A film's bolt writes `release_status: "Released"` and moves the viewer's own
  `Watch When Released` to `Active Watching`, any other status left alone.
- A movie-format anime or cartoon (`airing_type` `Movie`) is marked `Finished
  Airing`.

## `components/dashboard` and `components/seasonal`

The per-viewer parts of the dashboard, each one small component asking its own
endpoint. Which viewer gets which is in
[Dashboard](../pages/dashboard.md#index-dashboard--); `dashboardSections.js`
holds the choice as pure functions over the session (`isAdminDashboard`,
`dashboardSections`), so it is tested without a render.

| Component | What it is for |
|---|---|
| `DivisionHeader` | The sticky header of every division: its title alone |
| `DashboardSummary` | Pending registrations and open requests (`GET /api/dashboard/summary`). `alwaysShow` keeps it drawn when nothing waits |
| `LibraryLinks` | The nav's Library and Restricted rows as links (`useLibraryLinks()`, and the pure `libraryLinkGroups` and `libraryLinkRows`, laid out as `LIBRARY_ROWS`: Groups, then Watch, Read and Play below a rule) |
| `RecentlyAdded` | `GET /api/dashboard/recent?per_type=12`, one section per type. `rowsFor`, `cardVisibility` and `sectionsOf` turn "anime two rows, every other type one" into whole rows at each grid width |
| `RecentPipelineRuns` | The latest `GET /api/system/logs` rows |
| `AnnouncementEditor` | The one announcement editor (add, edit, delete), also drawn by `/system`'s Announcement & Notes card |
| `AdminDashboard` | The admin's own page, composed from them |
| `seasonal/CatalogueSeasonGrid` | One season's anime for a viewer without a list: `MediaCard`s, best MAL score first, with no status split. Both seasonal pages draw it in their catalogue version |

## `components/tracker`

**Detail pages**

| Component | What it is for |
|---|---|
| `MyTrackerCard` | The tracker slip of eight detail pages (anime, anime movie, movie, TV show, cartoon, comic, game, H-Game) - see [Tracker blocks](#tracker-blocks) |
| `EpisodeStepper`, `PausedAtInput` | Its stepper and its **Paused at** field, exported so the hentai page puts the same controls in its own slip. Both render nothing without `canTrack` |
| `BookTrackerBlock` | A book's reading progress, over the two-stage arc and chapter cursor (`arcStep`, `lib/bookUnits.js`) |
| `ProgressInput` | The typed half of every progress stepper - see [ProgressInput](#progressinput) |
| `GameCompletionBlock` | A game's completion selects - see [Tracker blocks](#tracker-blocks) |
| `MyCopiesEditor` | The edit format of a game's or h-game's Copies section: `GameCopiesEditor` over a draft of the viewer's own copies. **Save** writes them whole (`PUT /api/me/copies/{media_id}`); a refusal is shown under it with the draft kept, and **Cancel** drops the draft |
| `MarkReleaseButton` | The admin actions' release step. With `canTrack` false it carries none of the viewer's own fields (`RELEASE_PERSONAL_FIELDS`, `lib/releaseAction.js`) |
| `RelationsSection` | The "Related Entries" card. `onRows` is handed every row it loads, so the h-comic page names the hentai its derived animation status comes from without a second request |

**Dashboard**

| Component | What it is for |
|---|---|
| `DashboardCard`, `BookDashboardCard`, `ComicDashboardCard`, `GameDashboardCard`, `DashboardTable` | See [Dashboard cards](#dashboard-cards) |
| `WeeklySchedule` | One week's grid, titled `title (n)`; its only other control is the collapse toggle, when `collapsible` |
| `ComingNext` | The next-season block; its selection is the pure `selectComingNext` (`lib/comingNext.js`) |

**Orders** (following: [systems/orders/following.md](../../systems/orders/following.md))

| Component | What it is for |
|---|---|
| `OrderSection` | A group's order chips on two labelled rows, Custom then Built-in, an empty row not drawn |
| `OrderGuide` | An order's steps. `typeFilter` narrows them to one media type and keeps their whole-order numbers. The file also exports `MediaTypeFilter` (the order page's scope as type pills; one static pill on a single-type order) and the text-only `MediaScopeLine` the hub tab, the editor and `/orders` use |
| `OrderEditor` | Steps and parts dragged by a grip, plus a typed position box. Its arithmetic is the pure `orderLayout.js`: every move becomes one `PUT /reorder` body (`item_ids`, `section_ids`, every part's `section_positions`), empty parts included |
| `FollowOrderButton` | The Follow / Following toggle with the follow's importance picker (`FOLLOW_IMPORTANCE_OPTIONS`) |
| `FollowedOrders` | The dashboard's followed orders, under Coming Next |
| `FollowedOrderPanel` | What is next from this entry in the viewer's followed orders, under every entry page's header: the direct next, then the lookahead under a dashed "Coming up" rule |
| `FollowedStep` | One step line shared by those two; given `listId` it adds the skip toggle |
| `SkipToggle` | The follower's Skip / Skipped mark on one step, on the panel and on the order page's guide |

### Tracker blocks

`MyTrackerCard` and the pages' own blocks (`BookTrackerBlock`, and Manga's,
H-Comic's and Hentai's local ones) show only the viewer's own values. They take
`canTrack` (`self.list`, from `useViewScope().ownData`) and render **nothing**
without it. Each change saves through `hooks/useOwnTrackerSave.js` (plan flags
to `/api/me/plan-flags`, the rest to `/api/me/list`), never the catalogue PATCH.

`MyTrackerCard` drops what a type lacks rather than forking:

- The −/input/+ stepper is drawn **only when the caller passes an
  `onEpChange`**. A game passes none, so its card shows status, rating and the
  To Replay checkbox rather than an inert `0 / undefined` counter. `statusLabel`
  and `rewatchLabel` relabel it "Playing Status" / "To Replay".
- **Paused at** is drawn only with an `onTimeFinChange`, which the anime, TV,
  cartoon, anime movie and movie pages pass (`pausedPlaceholder` sets the
  films' `1:10:00`). It saves on blur or Enter and only when the trimmed text
  changed, a blank as `null`. A position the server cleared (an `ep_fin` step
  up, or becoming Completed) disappears as soon as the response lands.

`GameCompletionBlock` is deliberately not folded into `MyTrackerCard`, because
its columns are a game's only. Its rows come as `axes`:
`GAME_COMPLETION_AXES` by default, and `H_GAME_COMPLETION_AXES` (Completion
Level, All Endings, All CG and usefulness) on the h-game page. The completion
axes are columns on the entry: a select for `isAdmin`, saved by the catalogue
PATCH (`onChange`), a read-only `Chip` otherwise. An axis marked `{ personal:
true }` (usefulness) follows `canTrack` instead: a select saved to `/api/me`
(`onOwnChange`), absent for anyone else.

### Dashboard cards

The four cards take `view` (`"card"` | `"list"`). In `"list"` they reuse every
derivation and draw one `<EntryRow>` from `DashboardTable`, so list view adds no
second data path: a media type that gets its progress wrong gets it wrong in
both views, which is the point.

- `DashboardTable` defines the five columns (Title, Type, Status, Rating,
  Progress) once. A type writing its own `<td>`s would drift out of alignment
  the first time a column changed.
- Every row carries its unit in the Progress cell (`12/28 ep`, `97/364 ch`,
  `4/12 vol`, `44/144 iss`, `62/55 h`), because the types measure different
  things.
- List view has no stepper: a one-line row has nowhere to put a control without
  becoming a card again.
- The mode is one setting for the whole dashboard, kept per browser by
  `lib/dashboardView.js` (`cg1618:dashboard-view`), never on the server.
- `GameDashboardCard` is a card of its own rather than a third arm inside
  `DashboardCard`, whose `isReading` split serves the watch and read pair. A
  game's bar is read-only playtime against `progressEstimate` (achievements
  when the game reports a total and no estimate exists), so there is no progress
  callback to pass.

### ProgressInput

The typed half of every progress stepper: `EpisodeStepper`, `DashboardCard`
(Seasonal's too), `ComicDashboardCard`, `BookDashboardCard`, `BookTrackerBlock`
and the manga and h-comic counters.

- Typing edits a draft and saves nothing. Blur or Enter commits it (a phone's
  Done / Go key sends Enter); Escape drops it and shows the saved value.
- `onCommit` is called at most once per edit, never with the value already
  saved. An emptied box parses to 0.
- Every counter passes `decimal`, since every progress count is a float. Only
  manga's page of a volume (`vol_fin_page`) does not.
- `limit` (`{field, total, totalLabel}`) refuses a value below 0 or above the
  total before `onCommit`, with an error toast in the server's words: "Episodes
  watched (13) is above the episode total (12).", "Episodes watched cannot be
  below 0." (`countRefusal`, `lib/progressLimit.js`). The saved value then shows
  again.
- The dashboard cards leave `limit` out: their own handlers refuse the same
  values with the same toast. `BookTrackerBlock` and `BookDashboardCard` also
  refuse a typed arc number more than one past the arc rows ("Arcs read (3) is
  above the number of arc rows (2).").
- The − / + buttons beside it save at once, by
  [`lib/progressStep.js`](lib.md#progressstepjs).
- Add and Modify do not use it: their fields save with the form.
  `formCountProblem` (`lib/progressLimit.js`) refuses that save with a warning
  toast before anything is sent, for a negative count, a book unit's negative
  chapter count, or progress above the total the form displays.
