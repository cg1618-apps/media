# Detail pages: per type

Last verified: 2026-12-16

**Per-type differences**

| Page | Information card | Production card | Extras |
|---|---|---|---|
| Anime | in rows: 本傳/外傳, Airing Type, Season Part, and Remake (`Yes`) for a remake alone (not a remake says nothing); Airing Status, Total Episodes (with cumulative), Runtime (min); Release Season, Release Date JP/TW. Season Part carries a special's episode after it - `Season 2 第13集` from `season_part` and `ep_special`, `第13集` alone when there is no season part - and there is no Special Episodes row | Studio, 台灣代理商 (linked `publisher_refs`), Director, Producer, Music | **Genres** card (`GenresCard`) below Information; remark lives only in Notes; the Sources card leads with the exclusive source's row, "Netflix (Exclusive)" |
| AnimeMovie | in rows: Release Status, Release Type, Runtime; Release Date (an ONA) or Release Date JP/TW | Studio, 台灣代理商 (linked), Director | **Genres** card (`GenresCard`) below Information; no series query; the Sources card leads with the exclusive source's row, "Netflix (Exclusive)" |
| Movie | 本傳/外傳 and Movie Type; Director and Runtime; Release Status, Release Date TW and USA - three rows | — | **Genres** card (`GenresCard`); inline IMDb score block |
| TV | in rows: Region, 本傳 / 外傳 and Season (Season only when set); Airing Type, Airing Status, Release Date; Total Ep, Runtime (min) | — | **Genres** card (`GenresCard`); IMDb block with this season's rating, and the whole show's beside it when there is one |
| Cartoon | in rows: 本傳 / 外傳, Airing Type and Season (Season only when set); Airing Status, Release Date; Total Ep, Runtime Per Ep (min) | — | **Genres** card (`GenresCard`); IMDb block as TV's |
| Manga | in rows: Region, 本傳/外傳; Serialization Status, Release Date and End Date (End Date only when set); Next Volume (JP) and (TW), each only when set and the row only when either is; Volume Total, Chapter Total | 作者 or 原作/作畫, 台灣出版社 (linked), Anime Studio (card shown only when any value) | **Genres** card (`GenresCard`), below Production |
| Book | in rows: Region, Type, 本傳 / 外傳, Version (only when set); Serialization Status, Release Date JP (only when set), Release Date TW, End Date; Total Volumes (JP/KR), Vol Total (TW), Arc Total, Chapter Total, each only when set and the row only when any is | in rows: Author, Illustrator (only when set); 台灣出版社 (linked), Anime Studio - the card drawn when any of them is set | **Genres** card (`GenresCard`), below Production; **Units** card (`BookUnitsEditor` over the `units` relationship — volume/arc/story/chapter rows with a key, CN/EN name and, on an arc, a chapter count; a `manage.catalog` holder gets the editor with drag-to-reorder/add/remove and a Save → PATCH carrying each unit's own fields only (`bookUnitPayload`), everyone else a plain list keyed by each row's server-computed `display_key`. For a holder of `self.list` each row of that list carries the viewer's own rating select (`MY_RATINGS`, saved on change) and remark field (saved on blur), both through `useSaveMyBookUnit` → `PUT /api/me/book-units/{unit_id}`; an account holding both keys gets the editor and, under it, that list headed **My ratings**. The admin holds no `self.list` and gets no such control. Hidden entirely for a viewer when the book has no units) |
| Comic | in rows: 出版商 (linked), Type, Continuity, Era; Serialization Status, Release Year, Volume Label, Issue Total | — (no Production card) | cards in the order Information, **Events** (red pills), **Genres** (`GenresCard`); no `RelationsSection`, no `ScoreBlock` |
| Game | Type, Main / Remake (`is_main`), Base Game (a link to `/game/{base_game_id}`, only when set), Platform, Mode, Combat Mode (Exclusive Source is on the Sources card, in a section above Where to Play) — only what the game *is*; the rest sits in cards of its own, below | **Production & Release**: Developer (`studioValue`), 發行商 (`publisherValue`, labelled by `publisherLabel` rather than a bare literal), Director, Composer, Release Status, Release Date, Current Patch — always shown, with a dash for an empty field | **Genres** card (Genre, Theme and Label, a row each — the same `Label` vocabulary anime shows); **Reception** card (Metacritic / Metacritic User, each carrying its own denominator — `96 / 100`, `8.6 / 10` — via the exported `outOf` helper, a missing score showing the card's dash rather than a zero; the public verdict, not mine, which is the stamp on the cover); **Time to Beat** card (`TimeToBeatCard`, after Reception: Main, Main + Extra and Completionist from `hltb_main`, `hltb_main_extra` and `hltb_completionist`, HowLongToBeat's time-to-beat in hours, formatted by `hours` in `lib/gameHours.js` - only the recorded figures get a field, and with none recorded the card is left out); **Library** card (Ownership, server-derived; Copies, a count; Steam Progress Sync (only when set) — whether Steam may write this entry's progress, a fact about the source rather than an answer about a playthrough, so it sits with the copies while playing status and the four completion axes stay editable in the tracker and Completion blocks); **Progress** slip (`GameProgress`: playtime against `progressEstimate` - `hltb_main_extra`, or `hltb_main` when only that is recorded - achievements gated on `achievements_total` — nothing renders when neither figure exists, since "0 h / ? h" reads as "played none of it" rather than "never measured"); the **分歧 Choices** card (`ChoiceGraphCard`: a still preview of the game's choice graph and **View all**, see below); **Prices** card (MSRP in USD / JPY / TWD); **Copies** slip (`GameCopiesSection`: one row per `game_copy` — storefront and ownership as chips, then format, acquisition, price with the copy's own currency via `copyPrice`, acquired date, the sale as `sold EUR 7.50` (`copySale`), the copy's hours played as `12.5 h`, and remark — sorted by `position`. A viewer who can track (`ownData`, the condition the My tracker card uses) gets an **Edit** button in the slip's header, the same placement as the Related boxes' Edit: it swaps the rows for `MyCopiesEditor` (`components/tracker/MyCopiesEditor.jsx`) - the Add / Modify form's `GameCopiesEditor` over a draft of the viewer's copies - with **Save** and **Cancel**. Save sends the whole list to `PUT /api/me/copies/{media_id}` (`useSaveMyGameCopies`), toasts "Copies saved" and returns to the rows; a refusal - a value off its list, a malformed acquired date - is shown under the editor with the draft kept; Cancel drops the draft. A save invalidates the type's `media-item` and `media-list` queries, so the rows and the Library card's Ownership and Copies follow. With no copies the slip is drawn only for a viewer who can track, reading "No copies." beside Edit so a first copy can be added; for anyone else it is left out. An editor also edits the copies in the Add/Modify tab); a cover-side `ProgressRule` on `hours_played` over the same `progressEstimate`; `SourcesCard` with `igdbLink` (under "Where to Look Up") and `steamLink` (under "Where to Play", since a Steam store page is a storefront rather than a reference database), and the game's `guide` rows under "Guides and Notes", after Where to Look Up; the **Cast** slip (`CastSection`, the AniManga pages' own, from `useCasting("game", id)`), drawn just above the 圖鑑&名詞 Compendium card through `NotesBlocks`' `beforeGroup` - beside the 角色 notes it is read with, but a sibling of the card rather than a section in it, since the cast is not a note; hidden when there is no cast; no `RelationsSection`, no `ScoreBlock` |

**H-Comic** (`pages/detail/HComic.jsx`) is a gated type's page: App.jsx
routes to it only for a session that can see h-comic
([components.md](../components.md#gated-media-types)), and the API answers 404 to
any other, so the page itself re-checks nothing. It follows Manga's layout,
with the region deciding what shows (`lib/hComicRegion.js`):

| | JP | KR |
|---|---|---|
| Tracker counter | pages, `page_fin / page_total` | chapters, `ch_fin / ch_total`, beside **Behind official: N** from `ch_behind` (hand-set, never derived) |
| Information card | Region, Serialization Status, Originality, Animation Status, Series Number, Page Total, Release/End Date | Region, Serialization Status, Chapter Total, Chapters Behind Official, Official Source, Release/End Date |
| Credits card | 繪師 (`illustrator`), Club | 繪師, Club, Author |
| Naming card | the JP name | the KR name |
| Notes | remark, personal notes, reviews and the shared sections | the same, plus **亮點 Highlights** |

Both regions carry the tracker's reading status, rating, **usefulness**
(personal, like the rating) and Read Next / To Reread - a local
`HComicTrackerBlock`, drawn for `self.list` and saved through `saveOwn`;
**Behind official** is the work's and is also in the Information card; a **Genres** card (Genre
Plot / Appearance / Relation); `SourcesCard` with the KR official source as its
tag, and the MAL link under "Where to Look Up"; `RelationsSection`; a **Cast** slip, the shared
`CastSection` (characters only - an h-comic casting never carries a seiyuu);
the series number beside the
series link on JP. **Autofill & update** in the admin actions runs
`POST /replace/h-comic/{id}` - Tenrai's
manga record, fill-only.

A JP entry's **Animation Status** is hand-set or derived, as
`animation_status_source` says (`lib/hComicAnimation.js`). While a hentai
adapts the entry the server serves a derived status, and the Information card
shows it with **Derived from** and a link to each adapting hentai
(`adaptingHentai`). The names come from `RelationsSection`'s own rows, handed
up through its `onRows` prop, so naming them costs no request; until the rows
arrive the note reads "a linked hentai adaptation".

`HComicNotes.jsx` hands the notes page the entry row (so the KR-only
Highlights section is dropped on a JP entry), the cast's names (suggested in
the Highlights `names` inputs) and `highlight_group_order` - the viewer's own
order, or null - with a callback that saves a new one through
`useHighlightGroupOrderSaver` (`api/mutations/useMyHighlightGroupOrder.js`):
`PUT /api/me/highlight-group-order/{system_id}` with `{group_order}`, the new
order shown at once and every cached h-comic detail refreshed after. The
callback is passed only to a holder of `self.personal_notes`, so nobody else
is offered the reorder. Highlights read as one group per female character, a
row naming two under both; dragging a group by the grip on its header - or
ArrowUp / ArrowDown on that grip - saves the whole new order, and the rows
inside a group are not movable. The reorder is **provisional UI**: the
ordinary group grips, pending the owner's design for a per-user order
([systems/notes/highlights-and-guides.md](../../systems/notes/highlights-and-guides.md#h-comic-highlights-h_comic_highlights)).

**H-Game** (`pages/detail/HGame.jsx`) is the second gated type's page, routed
the same way. It is Game's page for what `h_game` holds: one `NotesProvider`
around the page, `MyTrackerCard` (playing status, rating, Play Next with the
platform group picker while queued, To Replay), a
Progress and Todo slip, the 分歧 Choices card (`ChoiceGraphCard`), the Prices card, the Copies slip with its
Edit (`GameCopiesSection`, imported from `Game.jsx`, passed `ownerType="h-game"`) and an Autofill button (DLsite,
then Game's IGDB and Steam Replace, through
`replaceSingle("h-game")`). What differs:

| | |
|---|---|
| Completion block | `GameCompletionBlock` with `H_GAME_COMPLETION_AXES`: Completion Level, All Endings, **All CG** - the work's, an editor's through the catalogue PATCH - and **usefulness**, the viewer's own (marked `personal` in the axes), drawn for `self.list` and written through `saveOwn` (`onOwnChange`) - no All Achievements or All Collected |
| Progress | `HGameProgress`: the main-story estimate and achievements - there is no playtime, so the cover's progress rule is achievements earned against the total |
| Information card | Type, Main / Remake (`is_main`), Base Game (an h-game), Series Number, Play Style, Platform, Language. A multi-choice list reads "None" when it is `[]` and a dash when it is `null` (`choiceText`) |
| Genres card | Genre, Theme, Genre Plot, Genre Appearance and Genre Relation, a row each; no Label |
| Presentation card | Art Style, H 演出 Art Style, H 演出形式, Dialogue Audio, Sound Effect — how it looks and sounds |
| Production & Release card | Developer (`studioValue`), Release Status / Date, Current Patch — always shown |
| Time to Beat card | `TimeToBeatCard`, as on Game - Main, Main + Extra, Completionist, only the recorded ones, and left out when none is |
| Library card | Ownership, Copies, Steam Progress Sync, as on Game |
| Sources | `SourcesCard` with `igdbLink`, `steamLink` and the two DLsite links under "Where to Play", and the h-game's `guide` rows under "Guides and Notes", after Where to Look Up |
| Notes | every game section, plus **亮點 Highlights** |

No Metacritic, no Cast and no `RelationsSection`. The provider is handed the
entry row, the viewer's own `highlight_group_order` and, for a holder of
`self.personal_notes`, the callback that PUTs a new one, exactly as on
H-Comic; an h-game has no cast, so the Highlights `names` inputs
take free text with no suggestions
([systems/notes/highlights-and-guides.md](../../systems/notes/highlights-and-guides.md#h-game-highlights-h_game_highlights)).

**Hentai** (`pages/detail/Hentai.jsx`) is the third gated type's page, routed
the same way. It is tracked like Cartoon: a local `HentaiTrackerBlock`
(watching status, rating, **usefulness**, Paused at, Watch next, To rewatch) whose slip
carries `MyTrackerCard`'s `EpisodeStepper` in its actions slot - `ep_fin` of
`ep_total`, `PUT /api/me/list/{id} { ep_fin }`, and `progressToast`'s "Marked
as Completed!" when a step reaches the total and the server finishes the row;
the whole slip is drawn only for `self.list` - then
`NamingCard`, and three cards - **Information** (Source
Material, Originality, Airing Status, Release Date, Episodes), **Credits** (Studio via `studioValue` and Director on one row, Author below, each person linked through `creditValue`) and
**Genres** (Genre Plot / Appearance / Relation), with a **Cast** slip between
Credits and Genres - the shared `CastSection`, characters with "voiced by"
every seiyuu, from `useCasting("hentai", …)`, drawn only when the entry has a
cast. The series number sits beside the series link. The left
column carries `SourcesCard` with `malLink` and `anidbLink` and `RelationsSection`. **Autofill & update**
in the admin actions is the single-entry Tenrai fetch (`replaceSingle("hentai")`: airing
status, release date, episode count, cover and the Official site / Twitter
reference rows, each only where blank). The AniDB link is the hand-typed one;
nothing fetches from AniDB.
`HentaiNotes.jsx` is the plain wrapper - the type has no notes section of its own.

`MarkAiringModal` is not used by any detail page; only `MediaCard` opens it.

**Notes.** Each `pages/detail/*Notes.jsx` is a one-liner around
`NotesTemplate` with `ownerType` = `anime | anime-movie | cartoon | collection
| comic | franchise | game | h-comic | h-game | hentai | manga | movie |
book | series | tv-show`
(`HComicNotes` also passes `owner`, `nameSuggestions`, `groupOrder` and
`onGroupOrderChange`; `HGameNotes` the same less `nameSuggestions`). `NotesProvider`
(`pages/notes/NotesContext.jsx`) fetches `/api/notes/sections?owner_type=` and
`/api/notes?owner_type=&owner_id=` (cancellable) and owns the mutations;
`NotesBlocks` renders a "Notes" card for ungrouped sections plus one card per
registry group, and hands `quotes`/`memes` sections to `QuoteSection` /
`MemeSection` — for an account holding the `quotes_memes` feature
(`hasFeature`). Without it both sections
are dropped from the registry the page draws, before either component can
fetch `/api/quote` or `/api/meme`. A personal section (`scope: personal` -
Personal Notes, the 神回 highlights, the to-do lists, Questions and the
rest) is dropped the same way for a **guest**, once auth has loaded and
there is no `username`: a guest has no rows in it and can write none, so it
is never drawn, not even empty. For a signed-in viewer the registry lists
it, and `/api/notes` returns only the viewer's own rows in it. Write controls are gated **per section**, from its
`scope`: a catalogue section - 備註 Remark among them - and Quotes and Memes
for a holder of `manage.catalog`, a personal one - 個人筆記 Personal Notes, the
reviews and advantages,
the highlight sections, the 待辦 todos, 存檔 Saves and 下周目目標 NG+ Goals
among them - for a holder of `self.personal_notes`; the admin holds neither
key and is drawn no control (components.md, `pages/notes`).
The personal values on catalogue rows - an item's collected and collected
amount, an enemy's beaten, an ending's completion, a stat's Mine, a mod's
status, each song's and each song list's status - are the viewer's own and
gated apart from their section: a holder of `self.personal_notes` (and of
the feature, for the music and mod statuses) edits its own inline on every
row, through `PUT /api/notes/{id}/mark`, whether or not it may write the
section, and the row's form never shows them; anyone else reads them. The
item and enemy cards carry an **NG reset** button for the same holder, which
asks in place and then clears its collected values and beaten across the
whole owner (`POST /api/notes/ng-reset`), toasting how many were cleared.
Both controls are **provisional UI**, plain controls pending the owner's
design.
A **mixed** section - 武器&裝備, 道具, 收集物, 敵人, 角色, 地理, 配裝&流派,
隊伍組成, 攻略資源 and Resources - holds catalogue rows and the viewer's own
personal rows together, the catalogue rows first within each group. A holder
of `manage.catalog` adds catalogue rows and edits, deletes and reorders those
only; anyone else holding `self.personal_notes` adds personal rows and edits,
deletes and reorders its own only, and sees the catalogue rows read-only. In
地理 Geography a catalogue writer is offered no personal row to nest under. A
personal row carries a **Mine** chip, **provisional UI** pending the owner's
design (components.md, `pages/notes`).
`SHAPES` maps all nine stored shapes to components,
`structured` → `StructuredSection` among them, so a new registry section needs
no frontend change as long as it reuses an existing shape — every one of the
game-only sections did. Group cards render in registry first-appearance order,
so a group's position is decided by where its first section sits in
`NOTE_SECTIONS`.

**The series' and franchise's notes show on an entry's detail page.** Every
entry detail page passes the `series` and `franchise` rows it already resolves
for its header to the notes (through the `*Notes.jsx` wrapper, or straight to
`NotesProvider` on Game.jsx and HGame.jsx; Anime Movie passes no series, since
it has none). Each section the entry has then also lists, after its own rows,
the rows the series and then the franchise hold in that section, each under a
mono "From series" / "From franchise" heading linking to the group's page,
read-only. 梗/迷因 Memes does the same with the series' and franchise's memes,
read from `/api/meme` since memes are not notes. The Modify tabs and the Add page's notes panel pass neither, so
they show the entry's own rows alone. The rules are in
[systems/notes/ui.md](../../systems/notes/ui.md#series-and-franchise-notes-on-an-entry).

**Game.jsx and HGame.jsx use no `*Notes.jsx` wrapper** (`GameNotes` and
`HGameNotes` are the Modify tabs'): each composes the three pieces itself, so
that 待辦 Todo renders inside its Progress slip (`NotesGroup groupKey="todo"`)
while everything else renders at the bottom (`NotesBlocks hideGroups={["todo"]}`),
from one provider and one fetch. `hideGroups` is the only
place the frontend names a registry key; see systems/notes.md.

**A section marked Not needed is not drawn.** Each page passes the entry's
`note_section_marks` keys to the provider as `hiddenSections`, which drops
them before layout: a card left with no section is not drawn, nor its entry in
the contents, and 待辦 leaves the Progress slip when every bucket is marked.
The marks are set on the Modify tab (`GameNotes`, `HGameNotes`): each section
card carries a **Not needed** toggle in its header and one button above the
cards marks every empty section, both kept by the form's Save - see
[systems/notes/groups.md](../../systems/notes/groups.md#not-needed-sections).

**The 分歧 Choices card** (`components/game-choices/ChoiceGraphCard.jsx`)
sits right after the Progress and Todo slip on both pages, inside the same
provider, because it reads the viewer's 存檔 Saves from it. It is a still
preview of the game's main story - fixed height, fitted to view, no pan,
zoom or clicks - headed by the endings count over the whole graph, groups
included ("x / y endings" done for a viewer who can mark, "y endings" for
anyone else), a **View all** button and an **Open page** link. View all
opens `ChoiceGraphModal`; Open page goes to the same graph on a page of its
own (`ChoicesPage`, below). Either is where the graph is browsed, marked and
edited: a
tab for the main story and one per group, the canvas in the middle, a left
drawer for the selected item or connection, and a right rail listing the
tab's starts and endings, each with **Show in graph**. An empty graph reads
"No story parts yet." and, for a manage.catalog holder, offers **Add the
first block**, which opens the modal on the new-item form.
The rules are in [systems/game-choices.md](../../systems/game-choices.md).

## ChoicesPage — `/choices/game/:publicId` · `/choices/h-game/:publicId`

File `pages/detail/ChoicesPage.jsx`, reached from the 分歧 Choices card's
**Open page**. The game or h-game the URL names (`useMediaItem`; an error
reads "Error Loading Choices"), its choice graph drawn by
`ChoiceGraphWorkspace` - the popup's header, tabs, drawer, canvas and rail,
with the same controls for the same viewers - filling the window under the
nav. The header's right end links **Back to the page**, the detail page.
It has its own `NotesProvider`, so the save badges are there as on the
detail page. The h-game path sits inside h-game's gated route, as
`/h-game/:publicId` does. The path carries no slug, so the detail page's
`/{type}/:publicId/:slug?` never reads "choices" as one; `choicesPath` in
`lib/entityPath.js` builds it.
