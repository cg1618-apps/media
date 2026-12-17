# Components: layout, cards and trackers

Last verified: 2026-12-16

- **`components/layout`** — `Layout` (canvas shell: Nav, outlet, footer, toast,
  scroll buttons), `Nav` + `NavSearch`, `ProtectedRoute`, `Toast`,
  `MediaLoadingState`, `LibraryLayout` (search / sort / filters / grid-table
  scaffold of the twelve media libraries), `LibraryToolbar` (the one toolbar
  row every library draws: a search field taking the remaining width,
  `SortControl`, the optional Filters button and the optional grid / table
  `ViewToggle`, then an optional `trailing` node), `SortControl` (the one sort
  control: a "Sort" caption outside the select, plain option labels, and a
  direction button - `aria-label="Reverse order"`, `aria-pressed` while
  reversed, its icon and title saying Ascending or Descending off the chosen
  option's `descending` flag; exported for any list that sorts, and used by
  every library toolbar, the hubs' media tabs and Characters tab and the
  collection hub's member grid), `LibraryTable` (the table every library's
  list view is: hairline rows, mono headers, a pinned header row; columns
  `{ key, header, render(row, ctx), thClass, tdClass, stopPropagation }`, a
  row opening `rowPath(row)` or calling `onRowClick(row)`),
  `EntityLibrary` (the whole page of the four entity libraries: title and
  count, toolbar, filter panel, empty state, grid or table - each page passes
  its list, filter defs, search match, sorts, card and columns),
  `entityColumns.jsx` (the entity libraries' list-view columns:
  `studioColumns`, `publisherColumns`, `personColumns`, `characterColumns`,
  built from `entityNameColumn` - a small thumbnail and the display name -
  `entryTypesColumn`, `countColumn` and `libraryColumns`' `myRatingColumn`),
  `FilterPanel` (the chip panel for a list of FilterDefs, used by
  `LibraryLayout`, the random picker, Picker Defaults and the entity
  libraries; see [FilterPanel](config-and-filters.md#filterpanel)) with its
  `FilterToggleButton` (the "Filters" button and active-chip count), `libraryColumns.jsx` (column and sort factories:
  `franchiseColumn`, `airingStatusColumn`, `myRatingColumn`, `malRatingColumn`,
  `imdbRatingColumn` (any IMDb field - TV shows and cartoons add one for
  `imdb_series_rating`), `watchButtonColumn`, `readButtonColumn`,
  `planFlagColumn`, `myRatingSort` (a factory: each library passes its public
  score sort and its title order, the two tie-breaks), `malRatingSort`,
  `imdbRatingSort`, `imdbAvgRatingSort` (the same sort labelled **IMDb AVG Rating**, for a TV show's or cartoon's season), `imdbSeriesRatingSort` (**IMDb Rating** - the whole show's), `usefulnessSort`; the factories that read the
  viewer's own value - `myRatingColumn`, the three status buttons,
  `planFlagColumn`, `myRatingSort`, `usefulnessSort` - carry `personal: true`
  themselves, see [The `personal` flag](config-and-filters.md#the-personal-flag)),
  `GroupedEntryPage`, `CollapsibleCardGrid`,
  `AdminTabBar`, `AdminActions` (every detail page's admin strip:
  a `start` group at the left end and an optional `end` group at the right
  end, which wraps to its own line on a narrow screen and stays
  right-aligned; no caption; `className` sets its outer spacing, `mb-8` by
  default - see [frontend/pages/entry-detail.md](../pages/entry-detail.md#detail-pages--typepublicid)),
  `FittedName`, `TierBadge`, and the in-page contents:
  `TableOfContents`, `ContentsBar` and `DetailContents` (see
  [In-page table of contents](table-of-contents.md#in-page-table-of-contents)).
- **`components/hub`** — `HubChrome` (`HubShell`, `GRID_CLS`, `Crumbs` (an
  optional `action` sits at the row's right-hand end),
  `AdminStrip` (`AdminActions` with **Edit** at its left end), `HeroCover`, `Field`, `HubTabs`, `Section`, `SELECT_CLS`,
  `pillCls`) and `HubStates`: the franchise/series/collection hub chrome in
  the archive look. `HeroCover` takes `cover`, the `{ url, focus }` a group
  resolver in `lib/covers.js` returns.
- **`components/cards`** — `FutureReleaseCard`, the card for a title not
  released yet, drawn by the Plan page's future-releases section and by
  Future Releases so the two cannot drift. It fills `MediaCard`'s
  `variant="future"` frame through its `coverBadges` and `meta` props: the
  type at the cover's top left (`futureTypeLabel` - the airing type on
  anime, TV show and cartoon, "Movie" on an anime movie, the type's label on
  the rest, so a hentai reads "Hentai"), the viewer's own franchise
  expectation at the top right for a holder of `self.list` only, Highest in
  the brand tone (`expectationTone`), and the linked platform icons at the
  bottom left. Under the title: the studio on an anime; the exact date and
  the runtime on a movie or an anime movie; the date alone on a TV show (no
  region), a cartoon, a comic or a hentai; the game type and date on a game
  or an h-game; the author and illustrator (`author_plot` / `author_draw`,
  named once when they are one person) and "Next vol." with its JP and TW
  dates - or the release date when no volume is announced - on a manga; the
  author and illustrator with the date on an h-comic; the book type and its
  own upcoming date, else its first release, on a book. An undated title
  reads TBD. `MediaCard` (one card for all twelve types,
  `variant="future"` being the frame above; its status button - drawn for a holder of `self.list`
  (`useViewScope().ownData`), movies included, and absent without a list,
  chip and all - comes from `getCardStatusConfig(type, status)`, which dispatches on the watch / read / **play** axis, and its
  progress line for a game is `hours_played` against `progressEstimate`
  (`lib/gameHours.js`: `hltb_main_extra`, or `hltb_main` when only that is
  recorded), rendered only when at least one of the two exists; for an h-comic it is
  `progressFor(entry)` - pages on JP, chapters on KR, nothing without a
  region; for an h-game, which records no playtime, it is achievements
  earned against the total, drawn only when there is a total; a hentai, one entry being one
  episode, has no progress line, and its meta line is the release year and
  airing status. Every card but `variant="future"` has one look, shared by
  the libraries and the franchise and series hubs' entry tabs: the films, the
  TV show and the games read `CardMeta` and every other type `LibraryMeta`,
  and each type's layout is tabled in
  [frontend/pages/hubs-and-orders.md](../pages/hubs-and-orders.md#hubs--franchiseid-seriesid-collectionid). On `variant="future"` the status
  select comes from `FUTURE_STATUS_OPTIONS`, keyed on the same axis, and the
  bolt from `BOLT_RELEASE`, which names the column that says a title is still
  unreleased — `airing_status` for the airing types, `release_status` for a
  movie, an anime movie or a game. A type on neither (a book, a manga) keeps
  the status button in place of the select and draws no bolt. A film's select offers Watch When Released
  where the airing types offer Watch When Airs, and its bolt writes
  `release_status: "Released"` and moves the viewer's own `Watch When
  Released` to `Active Watching`, any other status left alone. A movie-format
  anime or cartoon (`airing_type` `Movie`) is marked `Finished Airing`. The
  bolt first asks for the release details the entry is still missing
  (`releaseDetailFields`, `ReleaseDetailsModal`), as the detail page's release
  button does, and writes what was filled in with the release - catalogue
  fields through the catalogue PATCH, `my_watch_day` through `/api/me`. Its outside-score slot — the meta-line figure on anime, manga,
  book and anime movie — reads whichever column
  `scoreField` names, defaulting to `mal_rating`, so a library sorted by an
  AniList figure can point every card at `anilist_rating` instead.
  `variant="credit"` is the library card without the tracker - no progress,
  no status button - drawn by `CompanyCredits` for each entry a studio or
  publisher is credited on: it reads the credit payload
  (`app/services/domain/credit_cards.py`), titles itself by `display_name`,
  and per type (`CREDIT_META`, `CREDIT_CORNER`) shows the cover-corner label
  and the meta line [frontend/pages/entity-detail.md](../pages/entity-detail.md#studio--studiopublicid) tables; a
  type not listed there reads the library card's meta line),
  `PlatformIcons` (an entry's available `main` access platforms — 動畫瘋,
  Netflix, Disney+ and the rest — drawn as their `lib/sourceIcons.js` icons on
  `MediaCard`'s poster and `DashboardCard`'s chip row; a row with a url links
  to it, one without is faded, a value with no icon is skipped, and regional
  variants sharing one icon — `Toptoon TW` and `Toptoon KR` — draw it once),
  `CollectionCard`, `FranchiseCard` and `SeriesCard` (thin wrappers over one
  `GroupCard` body; each takes `cover`, a resolved `{ url, focus }`, and draws
  the viewer's own rating stamp and expectation chip of the tier only for a
  holder of `self.list`; `CollectionCard` adds its member count through
  `GroupCard`'s `badge` and `children`), `CharacterCard` (one card of `lib/characterCards.js` - a
  character, or one of its identities drawn dashed; the character library,
  the hubs' Characters tab and `/search`'s Characters tab draw it), and `StaffCard`
  (`PersonCard` / `StudioCard` / `PublisherCard` over one shared body — the
  person, studio and publisher libraries and `/search`'s People & companies tab all
  draw it; each carries the entity's `my_rating` as a `RatingStamp`, as the
  franchise and collection cards do; `PersonCard` shows `display_photo_file`,
  the server-resolved photo or fallback cover, positioned by
  `display_photo_focus`, the focus of whichever source won; `StudioCard` and
  `PublisherCard` show `display_logo_file` / `display_logo_focus` the same way —
  the logo or the newest visible credited entry's cover — and fall back to
  `logo_file` / `logo_focus` for a payload without them). Every card crops
  its image at the image's focal point (design-system.md, rule 9).
- **`components/dashboard`** — the per-viewer parts of the dashboard (`/`),
  each one small component asking its own endpoint; which viewer gets which
  is in [frontend/pages/dashboard.md](../pages/dashboard.md#index-dashboard--). `dashboardSections.js`
  holds the choice as pure functions over the session (`isAdminDashboard`,
  `dashboardSections`), so it is tested without a
  render. `DivisionHeader` is the sticky header every dashboard division uses: a
  title, with an eyebrow above it and a count at the right only when the
  division passes them. `DashboardSummary` (pending registrations and
  open requests, `GET /api/dashboard/summary`; `alwaysShow` keeps it drawn
  when nothing waits), `LibraryLinks` with `useLibraryLinks()` and the pure
  `libraryLinkGroups(sections)` (the nav's Library and Restricted rows,
  from `visibleSections`) and `libraryLinkRows(groups)` (those links laid
  out as `LIBRARY_ROWS`: Groups, then Watch, Read and Play below a rule), `RecentlyAdded` (`GET /api/dashboard/recent?per_type=12`, one section per type; `rowsFor`, `cardVisibility` and `sectionsOf` turn "anime two rows, every other type one" into whole rows at each grid width),
  `RecentPipelineRuns` (the latest `GET /api/system/logs` rows),
  `AnnouncementEditor` (add, edit and delete through the announcement
  routes, invalidating `["announcements"]`; the one announcement editor,
  also drawn by `/system`'s Announcement & Notes card), and
  `AdminDashboard`, the admin's own page composed from them.
- **`components/seasonal`** — `CatalogueSeasonGrid`, one season's anime for a
  viewer without a list: a grid of `MediaCard`s, best MAL score first
  (`sortByExternalScore`), with no status split. Both seasonal pages draw it
  in their catalogue version.
- **`components/tracker`** — `DashboardCard`, `BookDashboardCard`,
  `BookTrackerBlock` (the detail-page reading-progress widget; both drive
  the book two-stage arc/chapter cursor via `arcStep` in `lib/bookUnits.js`),
  `ComicDashboardCard`, `GameDashboardCard`, `DashboardTable`,
  `MyTrackerCard`, `MyCopiesEditor` (the edit format of a game's or
  h-game's Copies section, `GameCopiesSection`: `GameCopiesEditor` over a
  draft of the viewer's own copies, saved whole by **Save** through
  `useSaveMyGameCopies` (`PUT /api/me/copies/{media_id}`), which toasts and
  calls `onClose`; a refusal is shown under it with the draft kept, and
  **Cancel** calls `onClose`, dropping the draft), `GameCompletionBlock` (the game detail page's four
  completion selects — game-only columns, so deliberately not folded into
  `MyTrackerCard`, which eight detail pages render (anime, anime movie, movie,
  TV show, cartoon, comic, game, H-Game); manga, book, H-Comic and hentai draw
  their own tracker blocks. It takes its rows as `axes`:
  `GAME_COMPLETION_AXES` by default, and the h-game page passes
  `H_GAME_COMPLETION_AXES` - Completion Level, All Endings, All CG and
  usefulness. The completion axes are columns on the entry: a select for
  `isAdmin` that writes through `onChange` (the catalogue PATCH), a read-only
  `Chip` otherwise. An axis marked `{ personal: true }` - usefulness, a list
  field - follows `canTrack` instead: a select written through `onOwnChange`
  (`/api/me`) for a holder of `self.list`, absent for anyone else),
  `MarkReleaseButton` (the admin actions' release step; with `canTrack`
  false it carries none of the viewer's own fields - see
  `RELEASE_PERSONAL_FIELDS` in `lib/releaseAction.js`), `WeeklySchedule`
  (titled `title (n)`; at the right only its collapse toggle, when
  `collapsible`),
  `ComingNext` (the dashboard's next-season block; its selection is the pure
  `selectComingNext` in `lib/comingNext.js`), `FollowedOrders` (the
  dashboard's followed orders, under Coming Next), `FollowedOrderPanel`
  (what is next from the entry in the viewer's followed orders, under every
  entry detail page's header: the direct next, then the lookahead under a
  dashed "Coming up" rule), `FollowOrderButton` (the Follow / Following
  toggle with the follow's importance picker, `FOLLOW_IMPORTANCE_OPTIONS`),
  `FollowedStep` (one step line shared by those two views; given `listId`
  it adds the skip toggle), `SkipToggle` (the follower's Skip / Skipped mark
  on one step, on the panel and on the order page's guide),
  `RelationsSection` (its optional `onRows` prop is handed every row the card
  loads, so the h-comic page names the hentai its derived animation status
  comes from without a second request), `OrderSection` (its order chips on
  two labelled rows, Custom then Built-in, an empty row not drawn),
  `OrderGuide` (its `typeFilter` prop narrows the steps to one media type and
  keeps their whole-order numbers; the same file exports `MediaTypeFilter`,
  the order page's scope drawn as type pills — toggle pills with **All** on a
  cross-type order, one static selected-style pill on a single-type one —
  and the text-only `MediaScopeLine` the hub tab, the editor and the admin `/orders` page keep),
  `OrderEditor` (steps and parts dragged by a grip, plus a typed
  position box; its move arithmetic is the pure `orderLayout.js` beside
  it, which flattens the drawn blocks into a token stream - one token per step
  and per *empty* part - and turns every move into one `PUT /reorder` body:
  `item_ids`, `section_ids` and every part's `section_positions`).
  The four dashboard cards take a `view` prop (`"card"` | `"list"`). In
  `"list"` they reuse every derivation above their return and render one
  `<EntryRow>` from `DashboardTable` instead of a tile, so the dashboard's
  list view adds no second data path — a media type that gets its progress
  wrong gets it wrong in both views, which is the point. `DashboardTable`
  defines the five columns (Title, Type, Status, Rating, Progress) exactly
  once; a type writing its own `<td>`s would drift out of alignment with the
  others the first time a column changed. Because the four types measure
  different things, every row carries its unit in the Progress cell
  (`12/28 ep`, `97/364 ch`, `4/12 vol`, `44/144 iss`, `62/55 h`) — the column
  is five honest measurements rather than one dishonest one. There is no
  stepper in list view: a one-line row has nowhere to put a control without
  becoming a card again, so tracking stays in card view and on the entry
  page. The mode is chosen in the dashboard's one type-filter bar, is one setting
  for the whole dashboard, and persists per browser through
  `lib/dashboardView.js` (`cg1618:dashboard-view`) — never server-side.
  `MyTrackerCard` and the detail pages' own tracker blocks
  (`BookTrackerBlock`, and Manga's, H-Comic's and Hentai's local ones) show
  only the viewer's own values, so they take `canTrack` - `self.list`, which
  the page reads from `useViewScope().ownData` - and render **nothing** without
  it; with it every control is enabled. The page saves each change through
  `hooks/useOwnTrackerSave.js` (`useStatusToggle` underneath: plan flags to
  `/api/me/plan-flags`, the rest to `/api/me/list`), never the catalogue
  PATCH. `MyTrackerCard` renders its −/input/+ stepper **only when the caller
  passes an `onEpChange`**; a game passes none, so its card shows status, rating and
  the To Replay checkbox alone rather than an inert `0 / undefined` counter
  (`statusLabel` and `rewatchLabel` are what relabel it "Playing Status" /
  "To Replay"). The stepper itself is the exported `EpisodeStepper`, so the
  hentai page, whose tracker fields are its own, puts the same control in
  its own slip. The same rule drops the **Paused at** field: the card renders
  it only when the caller passes an `onTimeFinChange`, which the anime, TV,
  cartoon, anime movie and movie pages do (`pausedPlaceholder` sets the
  movies' `1:10:00`). The field is the exported `PausedAtInput` - a free-text
  input styled as the card's selects (`SELECT_CLS`), saved on blur or Enter
  and only when the trimmed text changed, a blank sent as `null`. It is keyed
  on the stored value, so a position the server cleared (an `ep_fin` step up,
  or becoming Completed) disappears as soon as the response lands. The hentai
  tracker renders `PausedAtInput` in its own slip. `EpisodeStepper` and
  `PausedAtInput` take `canTrack` too and render nothing without it.
- **`ProgressInput`** (`components/tracker/ProgressInput.jsx`) is the typed
  half of every progress stepper: `EpisodeStepper`, `DashboardCard`,
  `ComicDashboardCard`, `BookDashboardCard`, `BookTrackerBlock` and the
  manga and h-comic counters (Seasonal draws `DashboardCard`, so its stepper
  is the same one). Typing edits a draft and saves nothing; the draft is
  committed on blur or Enter — what a phone's Done / Go key sends, beside
  `inputMode="numeric"` (`"decimal"` with `decimal`) and
  `enterKeyHint="done"` — and Escape drops it and shows the saved value.
  Every progress counter passes `decimal`, since every progress count is a
  float; only manga's page of a volume (`vol_fin_page`) does not. The saved
  value is shown through `formatProgress`.
  `onCommit` is called at most once per edit, never with the value already
  saved. An emptied box parses to 0. `limit` (`{field, total, totalLabel}`)
  refuses a value below 0 or above `total` before `onCommit`, with an error
  toast in the server's words - "Episodes watched (13) is above the episode
  total (12).", "Episodes watched cannot be below 0." (`countRefusal`,
  `lib/progressLimit.js`); `EpisodeStepper`, `BookTrackerBlock` and the
  manga and h-comic counters pass it. The dashboard cards leave it out: their
  own handlers refuse the same values with the same toast, and
  `BookTrackerBlock` and `BookDashboardCard` refuse a typed arc number more
  than one past the arc rows ("Arcs read (3) is above the number of arc rows
  (2)."). A refused commit just shows the saved value again. The − / + buttons beside it call
  their handler directly and save at once, with the value `stepUp` /
  `stepDown` (`lib/progressStep.js`) give: the next integer in that
  direction, stopping at 0 and at the total. Add and Modify forms do not use
  it: their fields save with the form, and the save is refused by
  `formCountProblem` (`lib/progressLimit.js`) - a negative count, a book unit's
  negative chapter count, or progress above the total the form displays - as
  a warning toast before anything is sent.
  `GameDashboardCard` is a fourth dashboard card rather than a third arm
  inside `DashboardCard`: that file's `isReading` ternaries serve the
  watch/read pair, and a game's bar is read-only playtime against
  `progressEstimate` - Main + Extra, falling back to Main (achievements when the game reports a total and no estimate exists), so
  there is no progress callback to thread through.
