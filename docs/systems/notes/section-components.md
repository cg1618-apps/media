# Notes: section components

Last verified: 2026-12-16

## Music

An anime has four **song lists** — OP, ED, 插入曲 Insert Song and OST — and
every one is a `music_track` section holding the same row: the song's name
(`title`), the episode it plays in (`locator`, optional for every list), where to
hear it (`links`, any number of link pairs) and a remark (`content`). OP and
ED add a **Song Type** (`kind`), free text suggested from the "Song Type"
option category and starting on `normal`; insert songs and the OST have none.
A row must say something besides its type: any of name, episode, a link or a
remark. The rows are catalogue, written under `manage.catalog`.

**Two levels of status, both the viewer's own**: how far tracking a song has
got (`MUSIC_STATUSES`) and how far a whole *list* has got
(`MUSIC_TYPE_STATUSES`, both in
[options/constants.md](../../options/constants.md#apputilsconstantspy)). They
are personal values granted by the `music_status` feature, so an account
without it sees neither (see
[Personal values on catalogue rows](values.md#personal-values-on-catalogue-rows-note-marks)).

**The list status hangs on a `music_status` row**: `section = 'music_status'`,
`kind` = the list's section key, no status of its own.

- One row per `(anime, list)`, refused twice: by the router (422) and by
  `ix_note_one_music_status_per_kind`.
- Every anime created through the API gets the four rows at once, authored by
  the creating account (`seed_music_status`,
  `app/services/domain/music_status.py`, called through the anime spec's
  `create_hook`); an unmarked viewer reads each as "Not Done".
- The section is **hidden**: the page renders no card for it. Each song list
  names it in `type_status_section`, and `GET /api/notes/sections` resolves
  that section's vocabulary and default onto the list (`type_statuses`,
  `type_status_default`), so the status bar above a list is drawn from the
  registry alone.
- An import-time check keeps the two sides in step: the `music_status` kinds
  must be exactly the sections pointing at it.

**Waiting music.** A list or a song on Need, Pending or No Full Version is
waiting on something, and the Control Center's Music To Track lists every anime
where the **caller's own** status on one is such
(`GET /api/data-control/check/music`, `find_flagged_music(db, viewer)` in
`app/services/domain/music_review.py`). Another account's statuses never
list an anime, and a caller without the feature is listed nothing. `Not
Done` is not listed: every list starts there.

**Song link titles.** A song is heard on several services, so a song link's
title says which (`{"text": "YouTube", "url": "https://…"}`); on the four
song lists it is suggested from the "Song Source" option category
(`link_text_category`). Every other section's link titles are free text with
nothing to suggest them - see [Links](#links).

**彩蛋/致敬/細節 Easter Eggs/References/Details** sits last in 解析 on every entry type outside the gated
ones (last in 評論 for a game), and on series and franchise: a hidden reference,
where it plays and where somebody spotted it. One that recurs across a whole
series is noted once on the series, and each entry shows it under its own rows. It is `text_links` like the rest of
解析 - an optional episode in `locator`, a description in `content` and any
number of titled links in `links`.

## Links

Every link a note holds is a **titled link**, `{"text": str | null, "url":
str}`, whatever its section: text_links, name_links and music_track rows, an
episode_text section that `takes_links` (OP/ED 變動), and every structured
`links` field. The title is optional; the pill a link is drawn as reads it,
and the link's host when there is none. One editor writes them all
(`LinkPairsEditor`), and Save waits while a title has no URL rather than
dropping what was typed.

The server stores the one shape only. A bare URL string - from a page still
running an older bundle, or from an old backup - is read as a link with no
title (`NoteBase`, `as_link_pairs`). A link with any key but `text` and `url`
is refused by the request schema itself (`LinkPair`, `extra="forbid"`), and a
section that takes no links refuses one (422).

A row of 優點, 缺點, 優缺點, 大眾評價 or 解析 - text_links sections - is a
description, titled links, or both; at least one. A row of 小知識&技巧 Trivia & Tips is
any of a title, a description and titled links. 主線劇情, 支線劇情 and 角色劇情
carry no description: a plot row is its chapter and its links, an arc row
one or more titled links, the titles saying what each is. 各集評論 is an
episode and a comment with no links; 操作 Controls, 職業 Classes and 地理
Geography carry none either.

## Section components (`frontend/src/pages/notes/sections/`)

What each component is for, and what is surprising about using it, is in
[frontend/components/notes.md](../../frontend/components/notes.md).

| Component | Shape | Fields it shows |
| --- | --- | --- |
| `TextSection.jsx` | text | content |
| `TextLinksSection.jsx` | text_links | an optional Group on a `kind_is_group` section (彩蛋), locator (only if the section has a `locator_placeholder`), content, links; enforces `desc_required` / `locator_required` client-side |
| `EpisodeTextSection.jsx` | episode_text | locator, kind dropdown when `kinds` non-empty, content, and links when the section `takes_links` |
| `NameLinksSection.jsx` | name_links | an optional Group first on a `kind_is_group` section, then the title and links |
| `NameEntriesSection.jsx` | name_entries | title, kind dropdown when `kinds` non-empty, and the ordered `entries` array, dragged into order in the form. No section uses it. The shape, the column, the component and the Sheets parsing all stay — rows written in it are still in the database and still have to Pull |
| `StructuredSection.jsx` | structured | whatever `section.fields` declares ([StructuredSection](../../frontend/components/notes.md#structuredsection)) |
| `MusicTrackSection.jsx` | music_track | title, Song Type (`kind`, only where the section has one), episode, links, content; each song's status on its row and the list's in the card header |
| `QuoteSection.jsx` / `MemeSection.jsx` | external | adapt the long-lived quote/meme components; `MemeSection.jsx` also exports `GroupMemeRows`, the read-only memes of an entry's series and franchise |
| `LinkPairs.jsx` (+ `linkPairValues.js`) | — | the one link editor and read view of every section |
| `NamesInput.jsx` | — | the `names` input: chosen names as removable tags, and suggestions filtered by what is typed. Any other text is accepted on Enter, a comma, blur, or the `Add "<name>"` row while the text is not a suggestion |
| `groupedRows.js` | — | the pure rules of grouping and moving |
| `groupPaths.js` | — | the same for groups that nest, and the types one section suggests to another |
| `Loadout.jsx` | — | the read view of a `loadout` section's lists |
| `ui.jsx` | — | the cards, the fold, the draft popup, the badges and the [Not needed](groups.md#not-needed-sections) toggle every section shares |

**Groups by `kind`** (Resources and 彩蛋, `kindGroups.jsx`):

- The Group input offers the groups this owner's rows already use, and the
  section's `kind_category` values.
- Once any row has a group the card draws one heading per group, in the order
  each first appears among the rows, and the ungrouped rows last under "Other".
  With no row grouped the list is plain.
- Rows are folded and reordered in that drawn order, so dragging a row above
  another group's first row moves its group up.

**The fold in a structured section:**

- It counts top-level rows only - a shown row shows every child - and keeps a
  row on screen while it or anything under it is being edited or having a child
  drafted.
- A grip moves a row by its place among all its siblings, folded or not. A move
  that carries a row past the fold unfolds the section, so the row does not
  vanish.
- A grouped section is folded twice: **per group**, each group with its own
  toggle, and **by group** - the first three groups show (the nameless one
  counting last) and the rest fold behind "Show all groups (N)". A group
  holding the row being edited or added under stays on screen, and a group's
  grip works past the fold the same way. Three groups or fewer have no toggle.

## Remark as a note

- The owner tables have no `remark` column, nor do the five entity tables. An
  owner's remarks are its `remark` note rows.
- Nothing puts a `remark` on an entry, a group or an entity: their schemas
  declare none, their responses carry none, and a `remark` key in a create,
  update or patch body is ignored. Every remark is written on the notes page,
  through the notes API.
