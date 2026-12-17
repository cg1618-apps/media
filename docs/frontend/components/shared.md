# Components: shared controls and small folders

Last verified: 2026-12-16

- **`components/ui`** — `primitives.jsx` (see
  [design-system.md](../design-system.md#primitives-componentsuiprimitivesjsx)),
  `LazyImage.jsx`, the drop-in `<img>` every image is drawn with (see
  [design-system.md](../design-system.md) rule 8), and
  `Sortable.jsx`, the one reorder control every list uses: `SortableList`
  (`ids`, `onMove(from, to)`, `disabled`, `layout="grid"` for a tile grid,
  otherwise the drag is locked to the vertical axis), `SortableItem` (one row,
  rendered as `as`, carrying the drag transform), `DragHandle` (the grip a row
  is picked up by, labelled `Reorder <label>`; ArrowUp / ArrowDown on it move
  the row one place and keep focus on it), `useDragSensors` (the shared
  pointer sensor - a press must travel 4 px before it is a drag) and a
  re-exported `arrayMove`. Built on dnd-kit's pointer events, not native HTML5
  drag - see [design-system.md](../design-system.md#reordering-a-list).
  `CastEditor`, `BookUnitsEditor`, `GameCopiesEditor`, `ClubMembership`,
  `WorkImagesEditor`, `NameEntriesSection` and `StructuredSection` use it directly; `ResourceTree`,
  `OrderEditor` and the Fav 3x3 ranked list are not one flat list, so they
  build on dnd-kit's `useDraggable` / `useDroppable` with `useDragSensors` and
  the same ArrowUp / ArrowDown keys - the first two with the same grip and
  label, the ranked list by its whole row, which holds no inputs.
  `FavoriteStar` (`kind`, `item`) is the star that makes a quote or a meme
  the viewer's own favourite, on the Quote and Meme pages and in the notes
  page's Quotes and Memes sections. It renders nothing without
  `hasFeature("favourites")`, writes through `PUT
  /api/me/favorites/{kind}/{id}` (`api/mutations/useMyFavorite.js`,
  `useSetMyFavorite`), and refetches every quote and meme list
  (`FAVORITE_READ_KEYS`).
  `AutoGrowTextarea` is the textarea for a note's short free text - every
  notes section's description, remark and list-item field, and the text
  fields of `QuoteForm` and `MemeForm`, and a Resources item's body. It opens
  `rows` high (2 by default), fits its height to the text on every change, and
  stops at `max-h-80` (or the `maxHeight` class given), past which it scrolls.
  Manual resize is off unless `resizable` is set; then the drag handle shows,
  and once it has been dragged the box keeps that height rather than refitting
  on the next keystroke. The height comes from `scrollHeight`
  rather than CSS `field-sizing: content`, which Firefox lacks. A singleton
  text section's large box keeps its fixed 10 rows and drag handle.
- **`components/modals`** — `AnnouncementModal`,
  `MarkAiringModal`, `ReleaseDetailsModal` (the optional release date /
  broadcast slot / watch day prompt the detail pages' release button opens -
  see `pages.md`, Detail pages), `GroupCreateModal` (the confirmation a
  save shows before it creates a collection, franchise or series it names,
  one group per dialog - editable names, a franchise's types; see
  [admin-pages.md](../admin-pages.md), "Creating the missing franchise and
  series"), `GroupMatchModal` (`kind`, `text`, `matches`, `onUseExisting`,
  `onCreateNew`, `onCancel`: before that dialog, the existing groups of the
  tier sharing a name with the new one, each with **Use existing** - a
  series with its franchise, a franchise with its type - and **Create new**
  and **Cancel**), `CastCreateModal` (`characters`, `onConfirm`,
  `onCancel`: a save's question about the new characters in its cast -
  **Quick create**, or **Fill in details**: one form per character, gender,
  remark and four names, "n of N", **Back** / **Next** / **Create and
  proceed**, and **Quick create the rest**; see
  [admin-pages.md](../admin-pages.md), "New characters in the cast"), `DuplicateWarningModal` (the "Potential Duplicate" question an
  Add or Modify save asks: the matching media entries with franchise and
  season, Proceed Anyway or Cancel, in `ConfirmModal`'s chrome; see
  [admin-pages.md](../admin-pages.md), "The duplicate warning"),
  `ConfirmModal` (a yes/no question in the same chrome - `title`, body as
  children, `confirmLabel`, `danger` for a destructive confirm, Escape
  cancels; the Resources page's delete prompt, Disable on `/users`, and the
  request inbox's delete and its Done / Decline response prompt, which puts
  a textarea in the body),
  `OnceLinkModal` (a one-time link the server has just minted, in the same
  chrome - `title`, explanation as children, `link` in a read-only field,
  `expiresAt`, a **Copy link** button through `copyTextToClipboard`
  (`lib/clipboardImage.js`), and the line that it is shown only once; Escape
  or Close dismisses it; `/users`' reset link),
  `RequestModal` (files or edits a request - see [Requests](../../systems/requests.md)),
  `LogDetailsModal` (a Data Control Log row's operations, in the same chrome
  - `log`, `onClose`; reads `GET /api/system/logs/{id}` and tables each
  operation's trigger, time, duration and status, with its error and stored
  details beneath it (`lib/logDetails.js`); its `LogStatus` and `LogTrigger` are
  the log table's own cells; see [admin-pages.md](../admin-pages.md)).
- **`components/requests`** <a id="requests"></a> — requests and reports
  ([systems/requests.md](../../systems/requests.md)).
  - `RequestModal` (in `components/modals`) is the one form for a request,
    in `ConfirmModal`'s chrome. Filing from a page it takes `target`
    (`{type, id, label}`, shown read-only) and `pagePath` (sent, not shown);
    the general form has no target and offers a page-address field when the
    kind is a bug. With `request` it edits: kind and target are read-only, and
    it PATCHes `description` and `remark` only (an emptied remark is sent as
    null). Kinds come from `useConstants().request_kind`, labelled by
    `lib/requests.js`. A refusal (409 at the open-request limit, 422) is shown
    inline in the server's words and keeps the draft.
  - `ReportProblemButton` (`targetType`, `targetId`, `targetLabel`) — the
    small mono "Report a problem" text button. Drawn only when
    `has("self.requests")`; opens `RequestModal` on that target with
    `page_path` = the current pathname and the data-error kind. It sits at the
    right-hand end of the breadcrumb row on the twelve media detail pages and
    the five entity pages, and in `Crumbs`' `action` slot on the three hubs -
    the one header row every viewer sees, since the dashed admin strip is
    `manage.catalog` only. The placement is provisional, pending the owner's
    design; moving it means moving those call sites, not the component.
  - `RequestTarget` — one table cell's "what it is about": a link through the
    target's `nav_path`, plain text when there is none, the stored
    name plus "(deleted)" once the target is gone, the page address when there
    is no target.
- **`components/needs-work/`** — 待補充 Needs Work.
  - `NeedsWorkBadge` (`ownerType`, `ownerId`) — the danger `Chip` reading
    待補充 and the note while the owner is marked, a dashed **+ 待補充**
    `Chip` while it is not; either opens a popover (`role="dialog"`,
    closed by an outside click or Escape) holding `NeedsWorkControl` and a
    link to `/needs-work`. Drawn only when `has("manage.requests")`, once
    the mark is read; for anyone else it sends no request. Placed before
    `ReportProblemButton` on the fifteen owner pages.
  - `NeedsWorkControl` (`ownerType`, `ownerId`) — the checkbox and note
    field for a saved owner, in the badge popover; the checkbox is labelled
    just 待補充. Saves on its own: PUT on tick and on Save note, DELETE on
    untick. Drawn only when `has("manage.requests")`.
  - `NeedsWorkAddField` (`value`, `onChange`) — the controlled field of a
    form, on Add and in the Modify marks section, `value` being `{flagged,
    note}` (`EMPTY_NEEDS_WORK` when unmarked); writes nothing - the save's
    one request carries it as `needs_work`, Modify's only when the form
    changed it. Drawn only when `has("manage.requests")`.
  - `NeedsWorkNoteInput` (`value`, `onChange`, `id`) — the note field the
    other two and the Needs Work page's Edit note share: `QuickPicks` over
    the `Needs Work Note` option values (`useNeedsWorkCommonNotes`), and a
    `SuggestInput` offering the same values and nothing else. `id` is for a
    caller that labels it with its own `<label>`; without one the field is
    named "Needs Work note".
  - `CountryInput` (`components/forms/CountryInput.jsx`; `value`,
    `onChange`) — a studio's Countries field: a `MultiSelect` suggesting
    the `Country` common option values (`useCommonOptionValues` in
    `api/mutations/useCommonOptions.js`), with no chip row. The value is
    comma-separated text, like every tags field's form state
    (`lib/countries.js` turns it into the posted list, `null` when empty). A
    typed country outside the list is kept as typed. A publisher's single
    Country field (`PublisherFields` in `pages/add-tabs/PublisherAddTab.jsx`)
    is a `SuggestInput` over the same values, storing what is typed.
- **`components/plan`** — `PlanKindToggles`, `SizeGroupControls`,
  `PlatformGroupSelect` (the picker that files a queued game or h-game under
  a platform group, PATCHing its plan row through `usePlanPlatformGroup`;
  the Plan page's card and the detail pages draw this one control) and
  `PlanPlatformGroupField` (the game and h-game detail pages' "Platform
  group" field: the viewer's own `next` row found in `usePlanNextRows`,
  drawn only while the entry is queued and the row is loaded). The detail
  page passes it to `MyTrackerCard` as `watchNextGroup`, which the card
  draws after its Play Next toggle.
- **`components/resources`** — `ResourceTree` (the `/resources` tree: nested
  collapsible groups, items, and for a manage.catalog holder every add, edit,
  delete and move control, sharing drag state through a context) and
  `ResourceText` (one item body as plain text with its whitespace kept, every
  http(s) URL in it a link to a new tab, nothing interpreted as markup).
- **`components/picker`** — `ModeStrip` (the random picker's Franchise-plus-types strip: links on `/random`, buttons with an unsaved dot on `/random-defaults`) and `PickerWeights` (the picker's Weights tab, rendered from the tables in `lib/pickerWeights.js`).
- **`components/relations`** — `RelationGraph`, `RelationNode`, `FanEdge`,
  `ConnectPopup`, `EdgeInspector`, `NodePanel`, `RelationForm`,
  `RelationTypeFilter`. `RelationGraph.jsx` also exports `tokenColor(name)`,
  the hex behind a theme token read off `<html>` (React Flow's arrowhead
  markers cannot resolve `var(...)`); the choice graph uses it too.
- **`components/game-choices`** — a game's choice graph
  ([systems/game-choices.md](../../systems/game-choices.md)). `ChoiceGraphCard`
  (the 分歧 Choices slip on the game and h-game pages: a still preview of the
  main story fitted to view, the endings count over every group, "View all",
  "Open page", and "Add the first block" for a manage.catalog holder on an
  empty graph), `ChoiceGraphModal` (exports `ChoiceGraphWorkspace`, the whole
  graph filling its container - a Main story tab and one per group, pan,
  zoom, minimap, a left drawer for the selected item or connection with the
  admin's edit actions and the viewer's own mark, and a right rail of
  collapsible Starts and Endings lists with "Show in graph" - and, as its
  default, that workspace in a popup; `pages/detail/ChoicesPage.jsx` draws the
  same workspace as a page),
  `ChoiceGraph` (drawing only: the rows in, positions and sizes from
  `lib/choiceLayout.js`, every gesture out through a callback; `toFlow` maps
  a block to a `block` React Flow node and a choice or a condition to a
  `pill` one, and the layout's arrows to React Flow edges, and
  `connectionIntent` reads a drag from one item's bottom handle onto
  another's top handle as a connection), `ChoiceNode` (one block,
  content-sized, with its whole description and note, a start or ending icon
  and the save badge), `ChoicePill` (one choice or condition, a pill with its
  type's icon), `ChoiceEdge` (a plain arrow; a return is dashed and stepped),
  `ChoiceNodeField` (`ChoiceNodeSelect` and `ChoiceNodeName`, a save's
  `choice_node` field in `StructuredSection`), `useChoiceGraphView` (the
  graph query plus the viewer's saves from the page's `NotesProvider`,
  through `useOptionalNotes`) and the pure helpers in `choiceGraphData.js`
  (`ITEM_TYPES`, `BLOCK_KINDS`, `itemType`, `blockKindLabel`, `isBlock`,
  `itemLabel`, `itemsOfGroup`, `groupGraph`, `edgesFrom`, `edgesInto`,
  `savesByNode`, `saveLabel`, `marksByNode`, `endingCounts`, `blocksOfKind`,
  `itemsByLabel`). `testGraph.jsx` holds the component tests' shared graph
  and stubs.
- **`components/charts`** — `BarChart` (div-based, vertical).
