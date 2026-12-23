# Components: shared controls and small folders

Last verified: 2026-12-23

## `components/ui`

| Component | What it is for |
|---|---|
| `primitives.jsx` | Slips, chips, buttons and captions ([Primitives](../design-system.md#primitives-componentsuiprimitivesjsx)) |
| `LazyImage.jsx` | The drop-in `<img>` every image is drawn with ([design rule 8](../design-system.md#rules)) |
| `Sortable.jsx` | The one reorder control every list uses - see [Sortable](#sortable) |
| `FavoriteStar` (`kind`, `item`) | The star that makes a quote or a meme the viewer's own favourite, on the Quote and Meme pages and in the notes page's sections. Nothing without `hasFeature("favourites")`. It writes through `PUT /api/me/favorites/{kind}/{id}` (`useSetMyFavorite`) and refetches every quote and meme list |
| `AutoGrowTextarea` | The textarea for short free text - see [AutoGrowTextarea](#autogrowtextarea) |

### Sortable

Built on dnd-kit's pointer events, not native HTML5 drag; how a reorderable list
behaves is in [Reordering a list](../design-system.md#reordering-a-list).

- `SortableList` - `ids`, `onMove(from, to)`, `disabled`, and `layout="grid"`
  for a tile grid (otherwise the drag is locked to the vertical axis).
- `SortableItem` - one row, rendered as `as`.
- `DragHandle` - the grip, labelled `Reorder <label>`; ArrowUp / ArrowDown on it
  move the row and keep focus on it.
- `useDragSensors` - the shared pointer sensor, and a re-exported `arrayMove`.

`CastEditor`, `BookUnitsEditor`, `GameCopiesEditor`, `ClubMembership`,
`WorkImagesEditor`, `NameEntriesSection` and `StructuredSection` use it directly.
`ResourceTree`, `OrderEditor` and the Fav 3x3 ranked list are not one flat list,
so they build on dnd-kit's `useDraggable` / `useDroppable` with `useDragSensors`
and the same keys. The first two keep the same grip and label; the ranked list is
dragged by its whole row, which holds no inputs.

### AutoGrowTextarea

Used by every notes section's description, remark and list-item field, by
`QuoteForm` and `MemeForm`, and by a Resources item's body. It opens `rows` high
(2 by default), fits its height to the text, and stops at `max-h-80` (or
`maxHeight`), past which it scrolls.

- Manual resize is off unless `resizable` is set. Once dragged, the box keeps
  that height rather than refitting on the next keystroke.
- The height comes from `scrollHeight` rather than CSS `field-sizing: content`,
  which Firefox lacks.
- A singleton text section's large box is not one: it keeps its fixed 10 rows
  and drag handle.

## `components/modals`

`ConfirmModal` is the base: a yes/no question with `title`, body as children,
`confirmLabel`, and `danger` for a destructive confirm; Escape cancels. The
Resources delete prompt, Disable on `/users` and the request inbox's delete use
it, and so does the inbox's Done / Decline prompt, with a textarea in the body.
The others below that ask something share its chrome.

| Modal | What it asks or shows |
|---|---|
| `AnnouncementModal` | One announcement in full |
| `MarkAiringModal` | The viewer's own status once an entry is marked airing: Active watching, Passive watching or No change |
| `ReleaseDetailsModal` | The optional release date, broadcast slot and watch day prompt of the detail pages' release button ([Detail pages](../pages/entry-detail.md#detail-pages--typepublicid)) |
| `DuplicateWarningModal` | "Potential Duplicate": the matching media entries with franchise and season, Proceed Anyway or Cancel |
| `GroupMatchModal` | Before a group is created: the existing groups of the tier sharing a name with it, each with **Use existing** (a series with its franchise, a franchise with its type), then **Create new** and **Cancel** |
| `GroupCreateModal` | The confirmation before a save creates a collection, franchise or series: one group per dialog, editable names, a franchise's types |
| `CastCreateModal` | A save's question about the new characters in its cast: **Quick create**, or **Fill in details**, one form per character ("n of N", **Back** / **Next** / **Create and proceed**, **Quick create the rest**) |
| `OnceLinkModal` | A one-time link the server has just minted (`link`, `expiresAt`), with **Copy link** and the line that it is shown only once. `/users`' reset link |
| `RequestModal` | Files or edits a request - see [Requests](#componentsrequests) |
| `LogDetailsModal` | A Data Control Log row's operations (`GET /api/system/logs/{id}`): each one's trigger, time, duration and status, its error and stored details beneath (`lib/logDetails.js`). Its `LogStatus` and `LogTrigger` are the log table's own cells |

When a save asks the duplicate, group and cast questions, and what each answer
does, is in [Add page: saving](../admin-pages/add-saving.md).

## `components/requests`

Requests and reports ([systems/requests.md](../../systems/requests.md)).

- **`RequestModal`** (in `components/modals`) is the one form for a request.
  - Filing from a page it takes `target` (`{type, id, label}`, shown read-only)
    and `pagePath` (sent, not shown). The general form has no target and offers a
    page-address field when the kind is a bug.
  - With `request` it edits: kind and target are read-only, and it PATCHes
    `description` and `remark` only, an emptied remark as null.
  - Kinds come from `useConstants().request_kind`, labelled by
    `lib/requests.js`.
  - A refusal (409 at the open-request limit, 422) is shown inline in the
    server's words and keeps the draft.
- **`ReportProblemButton`** (`targetType`, `targetId`, `targetLabel`) is the small
  "Report a problem" text button, drawn only with `has("self.requests")`. It opens
  `RequestModal` on that target with the current pathname and the data-error
  kind.
  - It sits at the right-hand end of the breadcrumb row on the twelve media
    detail pages and the five entity pages, and in `Crumbs`' `action` slot on
    the three hubs: the one header row every viewer sees, since the admin strip
    is `manage.catalog` only.
  - The placement is provisional, pending the owner's design. Moving it means
    moving those call sites, not the component.
- **`RequestTarget`** is one table cell's "what it is about": a link through the
  target's `nav_path`, plain text when there is none, the stored name plus
  "(deleted)" once the target is gone, the page address when there is no target.

## `components/needs-work`

待補充 Needs Work ([/needs-work](../admin-pages/inboxes.md#needs-work-needsworkjsx)).
All are drawn only with `has("manage.requests")`.

- **`NeedsWorkBadge`** (`ownerType`, `ownerId`) - before `ReportProblemButton` on
  the fifteen owner pages: a danger chip with the note while the owner is
  marked, a dashed **+ 待補充** while it is not. Either opens a popover holding
  `NeedsWorkControl` and a link to `/needs-work`, kept inside the window's left
  edge on a phone. For anyone else it sends no
  request.
- **`NeedsWorkControl`** (`ownerType`, `ownerId`) - the checkbox and note field
  for a saved owner. **It saves on its own**: PUT on tick and on Save note,
  DELETE on untick.
- **`NeedsWorkAddField`** (`value`, `onChange`) - the same as a form field, on Add
  and in Modify's marks section, `value` being `{flagged, note}`
  (`EMPTY_NEEDS_WORK` when unmarked). **It writes nothing**: the save's one
  request carries it as `needs_work`, Modify's only when the form changed it.
- **`NeedsWorkNoteInput`** (`value`, `onChange`, `id`) - the note field those two
  and the Needs Work page share: `QuickPicks` over the `Needs Work Note` option
  values, and a `SuggestInput` offering the same values. `id` is for a caller
  with its own `<label>`; without one the field is named "Needs Work note".

## Country fields

`CountryInput` (`components/forms/CountryInput.jsx`) is a studio's Countries
field: a `MultiSelect` suggesting the `Country` common option values
(`useCommonOptionValues`, `api/mutations/useCommonOptions.js`). The value is
comma-separated text, like every tags field's form state, and `lib/countries.js`
turns it into the posted list, `null` when empty. A typed country outside the
list is kept as typed. A publisher's single Country field (`PublisherFields`) is
a `SuggestInput` over the same values.

## Other folders

| Folder | What it holds |
|---|---|
| `components/plan` | `PlanKindToggles`, `SizeGroupControls`, `PlatformGroupSelect` (files a queued game or h-game under a platform group; the Plan page's card and the detail pages draw this one control) and `PlanPlatformGroupField` (the detail pages' "Platform group" field, drawn only while the entry is queued and its `next` row is loaded; passed to `MyTrackerCard` as `watchNextGroup`) |
| `components/resources` | `ResourceTree` (the `/resources` tree: nested collapsible groups, items, and every add, edit, delete and move control for a `manage.resources` holder) and `ResourceText` (an item body as plain text with its whitespace kept, each http(s) URL a link to a new tab, nothing read as markup) |
| `components/picker` | `ModeStrip` (the random picker's Franchise-plus-types strip: links on `/random`, buttons with an unsaved dot on `/random-defaults`) and `PickerWeights` (the Weights tab, from the tables in `lib/pickerWeights.js`) |
| `components/relations` | `RelationGraph`, `RelationNode`, `FanEdge`, `ConnectPopup`, `EdgeInspector`, `NodePanel`, `RelationForm`, `RelationTypeFilter`. `RelationGraph.jsx` also exports `tokenColor(name)`, the hex behind a theme token, because React Flow's arrowhead markers cannot resolve `var(...)`; the choice graph uses it too |
| `components/game-choices` | A game's choice graph - see [game-choices](#componentsgame-choices) |
| `components/charts` | `BarChart` (div-based, vertical) |

### `components/game-choices`

What each piece draws and does is in
[Game choices: UI](../../systems/game-choices/ui.md).

| Piece | What it is for |
|---|---|
| `ChoiceGraphCard` | The 分歧 Choices slip on the game and h-game pages |
| `ChoiceGraphModal` | The whole graph in a popup. It exports `ChoiceGraphWorkspace`, the same thing filling its container, which `pages/detail/ChoicesPage.jsx` draws as a page |
| `ChoiceGraph` | Drawing only: the rows in, positions and sizes from `lib/choiceLayout.js`, every gesture out through a callback (`toFlow`, `connectionIntent`) |
| `ChoiceNode`, `ChoicePill`, `ChoiceEdge` | One block; one choice or condition; one arrow, a return dashed and stepped |
| `ChoiceNodeField` | `ChoiceNodeSelect` and `ChoiceNodeName`, a save's `choice_node` field in `StructuredSection` |
| `useChoiceGraphView` | The graph query plus the viewer's saves from the page's `NotesProvider` (`useOptionalNotes`) |
| `choiceGraphData.js` | The pure helpers: `ITEM_TYPES`, `BLOCK_KINDS`, `itemType`, `blockKindLabel`, `isBlock`, `itemLabel`, `itemsOfGroup`, `groupGraph`, `edgesFrom`, `edgesInto`, `savesByNode`, `saveLabel`, `marksByNode`, `endingCounts`, `blocksOfKind`, `itemsByLabel` |
| `testGraph.jsx` | The component tests' shared graph and stubs |
