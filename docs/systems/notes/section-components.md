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

**Two levels of status, both the viewer's own.** How far tracking a song has
got (Need, Pending, No Full Version, Done — `MUSIC_STATUSES`) and how far a
whole *list* has got ("All Done", "Done", "Need", "Pending", "No Full Version"
or "Not Done" — `MUSIC_TYPE_STATUSES` in `app/utils/constants.py`) are
personal values granted by the `music_status` feature: each account's own,
in its note mark, read into the row's `status` and written through
`PUT /api/notes/{id}/mark` (see
[Personal values on catalogue rows](values.md#personal-values-on-catalogue-rows-note-marks)).
An account without the feature sees neither. The list status hangs on a
`music_status` row: `section = 'music_status'`, `kind` = the list's section
key, no status of its own. One row per `(anime, list)`, refused twice by the
router (422) and by `ix_note_one_music_status_per_kind`. Every anime created
through the API gets the four rows at once, authored by the creating account
(`seed_music_status`, `app/services/domain/music_status.py`, called through
the anime spec's `create_hook`); an unmarked viewer reads each as "Not Done".

`music_status` is **hidden**: the page renders no card for it. Each song list
instead names it in `type_status_section`, and `GET /api/notes/sections`
resolves that section's vocabulary and default onto the list
(`type_statuses`, `type_status_default`), so the status bar above a list is
drawn from the registry alone — for a viewer holding the feature; for any
other, `type_status_section` is null and both are empty. An import-time check keeps the two sides in
step: the `music_status` kinds must be exactly the sections pointing at it.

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

The server stores the one shape only. A request carrying a bare URL string -
a page still running an older bundle - has it read as a link with no title
(`NoteBase`, `as_link_pairs`), and so does a Google Sheet backed up before
every link was titled (see the Sheets table below). A section that takes no
links refuses one (422).

A row of 優點, 缺點, 優缺點, 大眾評價 or 解析 - text_links sections - is a
description, titled links, or both; at least one. A row of 小知識&技巧 Trivia & Tips is
any of a title, a description and titled links. 主線劇情, 支線劇情 and 角色劇情
carry no description: a plot row is its chapter and its links, an arc row
one or more titled links, the titles saying what each is. 各集評論 is an
episode and a comment with no links; 操作 Controls, 職業 Classes and 地理
Geography carry none either.

## Section components (`frontend/src/pages/notes/sections/`)

| Component | Shape | Fields it shows |
| --- | --- | --- |
| `TextSection.jsx` | text | content |
| `TextLinksSection.jsx` | text_links | locator (only if the section has a `locator_placeholder`), content, links; enforces `desc_required` / `locator_required` client-side. On a section serving `move_targets` (the 待辦 buckets), each row also carries a native "Move to…" `<select>` beside Edit and Delete, shown to whoever may edit the row; picking a target calls `onUpdate(id, {section})`. On a `kind_is_group` section (彩蛋) the form opens with an optional Group whose `datalist` offers the owner's own groups and the section's `kind_category` values, and the card draws one heading per group exactly as `NameLinksSection` does — both read `kindGroups.jsx`. |
| `EpisodeTextSection.jsx` | episode_text | locator, kind dropdown when `kinds` non-empty, content, and links when the section `takes_links` — the same `LinkPairsEditor` and `LinkPairPills` as `TextLinksSection`, sent as titled links with URL-less ones dropped; a section without the flag sends no `links` key |
| `NameLinksSection.jsx` | name_links | on a `kind_is_group` section an optional Group first (a `datalist` over the groups this owner's rows already use, through `kindGroups.jsx`), then the title - placeheld "Description (optional)" - and links. Once any row has a group the card draws one heading per group, in the order each first appears among the rows, and the ungrouped rows last under "Other"; rows are folded and reordered in that drawn order, so dragging a row above another group's first row moves its group up. With no row grouped the list is plain. |
| `NameEntriesSection.jsx` | name_entries | title, kind dropdown when `kinds` non-empty, and the ordered `entries` array (each item a line of text or a labelled link, dragged into order in the form by its grip). No section uses it. The shape, the column, the component and the Sheets parsing all stay — rows written in it are still in the database and still have to Pull. |
| `StructuredSection.jsx` | structured | whatever `section.fields` declares — it is the only component here that does not know its own fields. Also owns drag-to-reorder (a grip per row from `components/ui/Sortable.jsx`; each drop is one `PATCH /api/notes/reorder`, applied on screen at once by `NotesContext`, with that section's grips disabled until the save settles), the inline `quick_edit` input, and, for a `hierarchical` section, the tree: an Add button per row that opens a draft carrying that row's id as `parent_id`, children indented behind a rule, and a move — among a row's own siblings, never to another parent — that flattens the whole tree depth-first. A free-text `select` naming an `option_category` renders as a `SuggestInput` over that category's values (`optionValues`, handed in by `NotesContext`) and stays free text; a `text` field naming `suggest_from` does the same over the names of the owner's rows in that section (`sectionTitles`). A `names` field renders as `NamesInput.jsx` in the form and as tags in the row, suggesting `sectionTitles` for its `suggest_from` where it names one and the cast otherwise. A `choice_node` field renders as `ChoiceNodeSelect` in the form (the owner game's items, grouped Start / Part / Ending / Choice / Condition, plus "Unknown item" for a link the list does not hold) and as a tag reading "At node: {title}" in the row (`ChoiceNodeName`), both from `components/game-choices/ChoiceNodeField.jsx`; the owner's id reaches them through a context the component sets from its `ownerId` prop, rather than through every form and row. A section with `group_by` (and not hierarchical) reads as groups instead of one list (`GroupedRows`, rules in `groupedRows.js`): each group header carries a grip (drag, or ArrowUp / ArrowDown on it), and the rows are not movable there; a **Group by** toggle in the card header switches to the flat list, where they are. A section with `groupable_by` gets a toggle in its card header that switches between that grouped view (one group per `select` value) and the flat list; there both the groups and the rows within a group carry grips — a row moves only within its own group — and every move sends the section's whole row order, grouped. A section both `hierarchical` and `groupable_by` (地理 Geography) groups its top-level rows instead, each drawn with its subtree (`groupRoots`), and its form leaves the group field out for a child draft or a child being edited. **The entry cap** counts top-level rows only - a shown row shows every child - and keeps a row on screen while it or anything under it is being edited or having a child drafted; a row's grip moves it by its place among all its siblings, folded or not, so the last row shown can still be moved down past the fold, and a move that carries a row past the cap unfolds the section so the row does not vanish. A grouped section is capped twice: **per group**, each group with its own toggle, and **by group** - the first three groups show (the nameless one counting last) and the rest fold behind "Show all groups (N)" / "Show fewer groups", the same three as the row cap. A group holding the row being edited or added under stays on screen, and a group's grip moves it by its place among all the groups, folded or not, so the last group shown can be moved down past the fold, which unfolds them. A section of three groups or fewer has no group toggle. Every grouped view folds this way - `group_by`, `groupable_by` and a grouped tree. |
| `NamesInput.jsx` | — | the `names` input: chosen names as removable tags, a combobox suggesting its `suggestions` (the cast, `nameSuggestions`, or a `suggest_from` section's names) filtered by what is typed, any other text accepted - on Enter (read through `hooks/useEnterToAdd.js`), a comma, blur, or the `Add "<name>"` row while the text is not a suggestion |
| `groupedRows.js` | — | pure: `groupNotes` (one group per name, a row under every name it carries, stored order first then first appearance, a trailing unnamed group only when a row names nobody), `movedGroupOrder`, `groupedIds`, `movedRow(groups, gi, from, to)` (a row taken out and put back at `to` within its own group, as a drop does), `namesOf`; and for a grouped tree, `groupRoots` (the roots grouped by a column, first appearance, ungrouped last), `treeIds` and `movedTreeIds` (every id depth-first in drawn order, with one sibling list's move applied) |
| `MusicTrackSection.jsx` | music_track | all four song lists: title, Song Type (`kind`, a `SuggestInput` over the `kind_category` values, only where the section has one, starting on `default_kind`), episode (`locator`), link pairs (`LinkPairsEditor`, labels suggested from `link_text_category`), content. Each song's status is not in the form: it is the viewer's own, a select on the row for a viewer holding `self.personal_notes` and the `music_status` feature (`canMark`), a tag for anyone else. The list's own status sits in the card header the same way: a select over `type_statuses` for that viewer, a tag for anyone else, reading the viewer's status on the `music_status` row for this section's key (the provider's `typeStatusNote`) or `type_status_default`. Both write through `PUT /api/notes/{id}/mark` with the key `status`; a list with no `music_status` row has nothing to mark and reads its default as a tag. |
| `LinkPairs.jsx` (+ `linkPairValues.js`) | — | `LinkPairsEditor` (repeatable optional title + URL, the title a `SuggestInput` when given `textOptions`) and `LinkPairPills` (pills labelled with the link's title, else the host): the one link editor and read view of every section - `TextLinksSection`, `NameLinksSection`, `EpisodeTextSection`, `MusicTrackSection` and every `links` field of `StructuredSection` |
| `QuoteSection.jsx` / `MemeSection.jsx` | external | adapt the long-lived quote/meme components; report counts. `MemeSection.jsx` also exports `GroupMemeRows`, the read-only memes of an entry's series and franchise |
| `ui.jsx` | — | `GroupCard`, `SectionCard` (and `SectionCardProvider`, which plugs a series' and franchise's read-only rows into it - see above), `ItemActions`, `useCollapsed`, the entry cap (`VISIBLE_ENTRIES`, `capEntries`, `useEntryCap`, `ShowAllToggle`), `DraftPopup` (the new-row form's non-modal panel), `PersonalBadge` (see below), `NotNeededToggle` (a game section's [Not needed](groups.md#not-needed-sections) toggle on the Modify page, drawn by `SectionCard` from its context's `notNeeded`), shared classes |

## Remark as a note

| Piece | Where |
| --- | --- |
| The owner tables have no `remark` column (`alembic/versions/r1e2m3a4r5k6_remark_column_to_note.py` moved it into `note`), nor do the five entity tables (`e1n2tremark3`). An owner's remarks are its `remark` note rows. | migration |
| Nothing puts a `remark` on an entry, a group or an entity: their schemas declare none, their responses carry none, and a `remark` key in a create, update or patch body is ignored. Every remark is written on the notes page, through the notes API. | `app/schemas/*`, `app/routers/_factory.py`, `collection.py`, `franchise.py`, `series.py` |
