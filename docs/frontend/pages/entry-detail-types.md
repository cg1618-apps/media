# Detail pages: per type

Last verified: 2026-12-25

What all twelve pages share is in [Detail pages: layout](entry-detail.md).

## Per-type differences

| Page | Information card | Production card | Extras |
|---|---|---|---|
| Anime | in rows: 本傳/外傳, Airing Type, Season Part, and Remake (`Yes`, for a remake alone); Airing Status, Total Episodes (with cumulative), Runtime (min); Release Season, Release Date JP/TW | Studio, 台灣代理商 (linked), Director, Producer, Music | **Genres** below Information |
| AnimeMovie | in rows: Release Status, Release Type, Runtime; Release Date (an ONA) or Release Date JP/TW | Studio, 台灣代理商 (linked), Director | **Genres** below Information; no series |
| Movie | in rows: 本傳/外傳 and Movie Type; Director and Runtime; Release Status, Release Date TW and USA | — | **Genres**; inline IMDb score block |
| TV | in rows: Region, 本傳 / 外傳 and Season (only when set); Airing Type, Airing Status, Release Date; Total Ep, Runtime (min) | — | **Genres**; IMDb block with this season's rating, and the whole show's beside it when there is one |
| Cartoon | in rows: 本傳 / 外傳, Airing Type and Season (only when set); Airing Status, Release Date; Total Ep, Runtime Per Ep (min) | — | **Genres**; IMDb block as TV's |
| Manga | in rows: Region, 本傳/外傳; Serialization Status, Release Date and End Date (only when set); Next Volume (JP) and (TW), each only when set; Volume Total, Chapter Total | 作者 or 原作/作畫, 台灣出版社 (linked), Anime Studio; drawn only when any is set | **Genres** below Production |
| Book | in rows: Region, Type, 本傳 / 外傳, Version (only when set); Serialization Status, Release Date JP (only when set), Release Date TW, End Date; Total Volumes (JP/KR), Vol Total (TW), Arc Total, Chapter Total, each only when set | Author, Illustrator (only when set); 台灣出版社 (linked), Anime Studio; drawn only when any is set | **Genres** below Production; [**Units**](#book-units) |
| Comic | in rows: 出版商 (linked), Type, Continuity, Era; Serialization Status, Release Year, Volume Label, Issue Total | — | **Events** (red pills) then **Genres**, after Information; no Related Entries, no `ScoreBlock` |
| Game | see [Game](#game) | Production & Release | see [Game](#game) |
| H-Comic, H-Game, Hentai | see [below](#h-comic) | | |

- An anime's **Season Part** carries a special's episode after it: `Season 2
  第13集` from `season_part` and `ep_special`, `第13集` alone when there is no
  season part. There is no Special Episodes row.
- An anime's remark lives only in Notes.
- On Anime and Anime Movie the Sources card leads with the exclusive source's
  row, "Netflix (Exclusive)".

## Book units

`BookUnitsEditor` over the `units` relationship: volume, arc, story and
chapter rows with a key, a CN/EN name and, on an arc, a chapter count.

- A `manage.catalog` holder gets the editor: add, remove, drag to reorder, and
  a Save that PATCHes each unit's own fields only.
- Everyone else gets a plain list keyed by each row's server-computed
  `display_key`.
- For a holder of `self.list` each row of that list carries the viewer's own
  rating select (saved on change) and remark field (saved on blur), through
  `PUT /api/me/book-units/{unit_id}`.
- An account holding both keys gets the editor and, under it, that list headed
  **My ratings**. The admin holds no `self.list` and gets no such control.
- Hidden entirely for a viewer when the book has no units.

## Game

`pages/detail/Game.jsx`. No `RelationsSection` and no `ScoreBlock`.

- **Information** holds what the game *is*: Type, Main / Remake
  (`is_main`), Base Game (a link to `/game/{base_game_id}`, only when set),
  Platform, Mode, Combat Mode, then how long it is and how it was received:
  - HowLongToBeat's Main, Main + Extra and Completionist (`hltb_main`,
    `hltb_main_extra`, `hltb_completionist`) in hours. Only the recorded
    figures get a field, and with none the row is left out.
  - Metacritic and Metacritic User, each with its own denominator
    (`96 / 100`, `8.6 / 10`); a missing score shows a dash, never a zero. It is
    the public verdict; the viewer's own is the stamp on the cover.

  Exclusive Source is on the Sources card, in a
  section above Where to Play.
- **Production & Release**: Developer, 發行商, Director, Composer, Release
  Status, Release Date, Current Patch, and the MSRP in USD / JPY / TWD. Always shown, with a dash for an empty
  field.
- **Genres**: Genre, Theme and Label, a row each. Label is the vocabulary
  anime shows.
- **Library & Copies**: one slip holding the **Library** card and, under it, the
  [Copies slip](#the-copies-slip) (`GameLibrarySection`, shared with H-Game).
  Library has Ownership (server-derived), Copies (a count), and Steam
  Progress Sync, only when set: whether Steam may write this entry's progress.
  That is a fact about the source rather than an answer about a playthrough,
  so it sits with the copies, while playing status and the four completion
  axes stay in the tracker and Completion blocks.
- **Progress** slip (`GameProgress`): playtime against `progressEstimate`
  (`hltb_main_extra`, or `hltb_main` when only that is recorded), and
  achievements when there is an `achievements_total`. Nothing is drawn when
  neither figure exists, since "0 h / ? h" reads as "played none of it" rather
  than "never measured". The cover carries a rule of `hours_played` over the
  same estimate.
- **分歧 Choices** card: see [Choices](#the-分歧-choices-card).
- **Sources**: the IGDB link under Where to Look Up; the Steam link under Where
  to Play, since a Steam store page is a storefront rather than a reference
  database; the game's `guide` rows under Guides and Notes.
- **Cast** slip, just above the 圖鑑&名詞 Compendium card: beside the 角色
  notes it is read with, but a sibling of the card rather than a section in
  it, since the cast is not a note. Hidden when there is no cast.

### The Copies slip

`GameCopiesSection`, one row per `game_copy` in `position` order: storefront
and ownership as chips, then format, acquisition, price in the copy's own
currency, acquired date, the sale as `sold EUR 7.50`, the copy's hours played
as `12.5 h`, and the remark.

A viewer who can track (`self.list`) gets an **Edit** button in the slip's
header, placed as the Related boxes' Edit. It swaps the rows for
`MyCopiesEditor`, the Add / Modify form's editor over a draft of the viewer's
own copies. **Save** sends the whole list to `PUT /api/me/copies/{media_id}`;
how it saves and refuses is in
[components](../components/layout-and-cards.md). After a save the rows and the
Library card's Ownership and Copies follow.

With no copies the slip is drawn only for a viewer who can track, reading "No
copies." beside Edit so a first copy can be added; for anyone else it is left
out. An editor can also edit the copies in the Add/Modify tab.

## H-Comic

`pages/detail/HComic.jsx` is a gated type's page: `App.jsx` routes to it only
for a session that can see h-comic
([components.md](../components.md#gated-media-types)), and the API answers 404
to any other, so the page itself re-checks nothing. It follows Manga's
layout, with the region deciding what shows (`lib/hComicRegion.js`):

| | JP | KR |
|---|---|---|
| Tracker counter | pages, `page_fin / page_total` | chapters, `ch_fin / ch_total`, beside **Behind official: N** from `ch_behind` (hand-set, never derived) |
| Information card | Region, Serialization Status, Originality, Animation Status, Series Number, Page Total, Release/End Date | Region, Serialization Status, Chapter Total, Chapters Behind Official, Official Source, Release/End Date |
| Credits card | 繪師 (`illustrator`), Club | 繪師, Club, Author |
| Naming card | the JP name | the KR name |
| Notes | remark, personal notes, reviews and the shared sections | the same, plus **亮點 Highlights** |
| Beside the series link | the series number | — |

Both regions carry:

- the tracker's reading status, rating, **usefulness** (personal, like the
  rating) and Read Next / To Reread, for a holder of `self.list`. **Behind
  official** is the work's, not the viewer's;
- a **Genres** card (Genre Plot / Appearance / Relation), Related Entries, and
  a **Cast** slip of characters only - an h-comic casting never carries a
  seiyuu;
- Sources with the KR official source as its tag, and the MAL link under Where
  to Look Up;
- **Autofill & update**, Tenrai's manga record, fill-only.

A JP entry's **Animation Status** is hand-set or derived, as
`animation_status_source` says. While a hentai adapts the entry the server
serves a derived status, and the Information card shows it with **Derived
from** and a link to each adapting hentai. The names come from the Related
Entries rows, so until those arrive the note reads "a linked hentai
adaptation".

**亮點 Highlights** read as one group per female character, a row naming two
under both; the `names` inputs suggest the cast. A holder of
`self.personal_notes` may reorder the groups - by the grip on a header, or
ArrowUp / ArrowDown on it - which saves the viewer's own whole order
(`PUT /api/me/highlight-group-order/{system_id}`); nobody else is offered the
reorder, and rows inside a group are not movable. The reorder is **provisional
UI**: the ordinary group grips, pending the owner's design
([highlights-and-guides.md](../../systems/notes/highlights-and-guides.md#h-comic-highlights-h_comic_highlights)).

## H-Game

`pages/detail/HGame.jsx`, routed the same way. It is Game's page for what
`h_game` holds: the tracker with Play Next, its platform group picker and To
Replay, the Progress and Todo slip, the 分歧 Choices card, and Library &
Copies with its Edit. **Autofill & update** asks DLsite, then Game's
IGDB and Steam. What differs:

| | |
|---|---|
| Completion block | Completion Level, All Endings, **All CG** - the work's, an editor's through the catalogue PATCH - and **usefulness**, the viewer's own, drawn for `self.list`. No All Achievements or All Collected |
| Progress | `HGameProgress`: the main-story estimate and achievements - there is no playtime, so the cover's progress rule is achievements earned against the total |
| Information card | Type, Main / Remake (`is_main`), Base Game (an h-game), Series Number, Play Style, Platform, Language, and the time-to-beat row as on Game. A multi-choice list reads "None" when it is `[]` and a dash when it is `null` |
| Genres card | Genre, Theme, Genre Plot, Genre Appearance and Genre Relation, a row each; no Label |
| Presentation card | Art Style, H 演出 Art Style, H 演出形式, Dialogue Audio, Sound Effect — how it looks and sounds |
| Production & Release card | Developer, Release Status / Date, Current Patch, the MSRP per region — always shown |
| Sources | as Game's, with the two DLsite links under Where to Play too |
| Notes | every game section, plus **亮點 Highlights** |

No Metacritic, no Cast and no Related Entries. Highlights' group order works
as on H-Comic; an h-game has no cast, so the `names` inputs take free text
with no suggestions
([highlights-and-guides.md](../../systems/notes/highlights-and-guides.md#h-game-highlights-h_game_highlights)).

## Hentai

`pages/detail/Hentai.jsx`, routed the same way, is tracked like Cartoon:

- **Tracker**, for `self.list`: watching status, rating, **usefulness**,
  Paused at, Watch next, To rewatch, and the episode stepper, `ep_fin` of
  `ep_total`, with "Marked as Completed!" when a step reaches the total.
- **Information** (Source Material, Originality, Airing Status, Release Date,
  Episodes), **Credits** (Studio and Director on one row, Author below, each
  person linked) and **Genres** (Genre Plot / Appearance / Relation), after
  the Naming card.
- **Cast** between Credits and Genres: characters with "voiced by" every
  seiyuu, drawn only when the entry has a cast.
- The series number beside the series link; in the left column, Sources with
  the MAL and AniDB links, and Related Entries.
- **Autofill & update** is the single-entry Tenrai fetch: airing status,
  release date, episode count, cover and the Official site / Twitter reference
  rows, each only where blank. The AniDB link is the hand-typed one; nothing
  fetches from AniDB.
- The type has no notes section of its own.

## Notes

Each `pages/detail/*Notes.jsx` is a one-liner around `NotesTemplate` with its
`ownerType`: `anime | anime-movie | cartoon | collection | comic | franchise |
game | h-comic | h-game | hentai | manga | movie | book | series | tv-show`.
What the notes page does is in [systems/notes/ui.md](../../systems/notes/ui.md),
and how it is built in [components/notes.md](../components/notes.md). On a
detail page:

- Ungrouped sections share one "Notes" card and each registry group has its
  own, in registry first-appearance order, so a group's position is decided by
  where its first section sits in `NOTE_SECTIONS`. A new registry section
  needs no frontend change as long as it reuses an existing shape.
- **Quotes and Memes** are dropped without the `quotes_memes` feature, before
  either can fetch.
- **Personal sections** are never drawn for a guest, who has no rows in one
  and can write none. For a signed-in viewer `/api/notes` returns only their
  own rows.
- **Write controls are per section**: a catalogue section (備註 Remark among
  them), Quotes and Memes for a holder of `manage.catalog`; a personal one
  (個人筆記 Personal Notes, the reviews and advantages, the highlights, the
  待辦 todos, 存檔 Saves, 下周目目標 NG+ Goals) for a holder of
  `self.personal_notes`. The admin holds neither key and is drawn no control.
- **Mixed sections** hold catalogue rows and the viewer's own personal rows
  together, the catalogue rows first within each group. A `manage.catalog`
  holder writes the catalogue rows only; anyone else holding
  `self.personal_notes` writes its own only. Which sections, and the **Mine**
  chip, are in [components/notes.md](../components/notes.md).
- **Personal values on catalogue rows** - an item's collected and collected
  amount, an enemy's beaten, an ending's completion, a stat's Mine, a mod's
  status, each song's and each song list's status - are the viewer's own. A
  holder of `self.personal_notes` (and of the feature, for the music and mod
  statuses) edits its own inline, whether or not it may write the section;
  anyone else reads them. The item and enemy cards carry an **NG reset**
  button for the same holder, which asks in place and then clears its
  collected values and beaten across the whole owner. Both controls are
  **provisional UI**, pending the owner's design.

**The series' and franchise's notes show on an entry's detail page**, read-only,
after the entry's own rows in each section the entry has, under "From series" /
"From franchise" headings linking to the group's page; 梗/迷因 Memes does the
same with their memes. Anime Movie has no series rows, since it has no series.
The rules are in
[systems/notes/ui.md](../../systems/notes/ui.md#series-and-franchise-notes-on-an-entry).

**Game.jsx and HGame.jsx use no `*Notes.jsx` wrapper** (`GameNotes` and
`HGameNotes` are the Modify tabs'): each composes the pieces itself, so that
待辦 Todo renders inside its Progress slip while everything else renders at
the bottom, from one provider and one fetch.

**A section marked Not needed is not drawn**: a card left with no section is
not drawn, nor its entry in the contents, and 待辦 leaves the Progress slip
when every bucket is marked. The marks are set on the Modify tab - see
[systems/notes/groups.md](../../systems/notes/groups.md#not-needed-sections).

## The 分歧 Choices card

`components/game-choices/ChoiceGraphCard.jsx` sits right after the Progress
and Todo slip on the game and h-game pages: a still preview of the game's main
story with the endings count, a **View all** button that opens the graph in a
popup and an **Open page** link to the page below, where the graph is browsed,
marked and edited. It sits inside the page's notes provider because it reads
the viewer's 存檔 Saves from it. The card, the popup and their empty states are
in [systems/game-choices/ui.md](../../systems/game-choices/ui.md); the rules in
[systems/game-choices.md](../../systems/game-choices.md).

## ChoicesPage — `/choices/game/:publicId` · `/choices/h-game/:publicId`

File `pages/detail/ChoicesPage.jsx`, reached from the 分歧 Choices card's
**Open page**. The choice graph of the game or h-game the URL names, in the
popup's workspace with the same controls for the same viewers, filling the
window under the nav; **Back to the page** links to the detail page. A failed
load reads "Error Loading Choices". Save badges show as on the detail page.

The h-game path sits inside h-game's gated route, as `/h-game/:publicId` does.
The path carries no slug, so the detail page's `/{type}/:publicId/:slug?`
never reads "choices" as one; `choicesPath` in `lib/entityPath.js` builds it.
