# Entry types: per type

Last verified: 2026-12-16

## H-Comic regions (`REGION_CLEARS`, `app/services/domain/h_comic.py`)

Rules, and which fields each region clears: [R09](../business-logic/R09-labels-and-gated-types.md#h-comic-region-jp--kr-and-the-fields-it-clears). The columns are `REGION_CLEARS` (the media entry) and `LIST_REGION_CLEARS` (the reader's `user_media_list` row); the other region's name column is kept, not cleared - a name is harmless.

The clears run in the registry's `progress_hook` / `progress_hook_list`, which the router factory calls on create, update and the tracker PATCH; Pull and Calculate run `enforce_h_comic_invariants` over the whole table instead (and `enforce_gated_label_invariants` for the label) ([data-actions.md](../data-actions.md)).

## H-Comic animation status (`attach_animation_status`, `app/services/domain/h_comic.py`)

Rules: [R09](../business-logic/R09-labels-and-gated-types.md#how-an-h-comics-animation-status-is-set).

A JP h-comic's `animation_status` is **derived at read time** when the entry
has one or more `adaptation` relations from a hentai - the row
`hentai -adaptation-> h-comic`, read "the hentai is the Adaptation of the
h-comic" ([systems/relations.md](../systems/relations.md)). A row the other way
round, or of another kind, does not count.

| Adapting hentai | Served `animation_status` | `animation_status_source` |
|---|---|---|
| at least one is `Airing` or `Finished Airing` | `Animated` | `derived` |
| all others (`Not Yet Aired`, `Canceled`, blank) | `Announced` | `derived` |
| none | the stored hand-set value | `manual` |

Only a JP entry derives it. A KR entry has no animation status (it is
cleared), so it serves `null` for both; an entry with no region, or a region
off the list (older data, Pull), is not derived and serves the stored
hand-set value as `manual`, and a write is not guarded. The column always keeps the hand-set value, so deleting the relation
restores it and nothing needs recomputing when an airing status changes. The
list, detail and search reads derive it for the whole page in one query.

While the status is derived, a write that names the derived value (the form
sending back what it was served) is not stored, and a write naming any other
value is refused (422) - it could not take effect while the relation stands.

The SPA follows `animation_status_source` (`frontend/src/lib/hComicAnimation.js`).
While it is `derived`, the h-comic detail page shows the status with "Derived
from" and a link to each adapting hentai - read from the rows its Related
entries card already loaded (`RelationsSection`'s `onRows`), so naming them
costs no request - and the h-comic form shows the value read-only and leaves
`animation_status` out of the body it sends (`hComicFieldsPayload`). A
hand-set status is an ordinary select.

## H-Game fields (`app/services/domain/h_game.py`)

The fixed-choice fields carry closed vocabularies from `app/utils/constants.py`
([options.md](../options.md)), not system options:

| Column | Shape | Values |
|---|---|---|
| `playstyle` | single | `H_GAME_PLAYSTYLES`: `ADV`, `VN`, `RPG`, `SLG`, `ACT`, `Other` |
| `language_availability` | single | `H_GAME_LANGUAGE_AVAILABILITY`: `官方中文`, `非官方中文`, `中文補丁`, `無中文` |
| `dialogue_audio` | JSONB list | `H_GAME_AUDIO_AVAILABILITY`: `一般對話`, `H場景` - which parts are voiced |
| `sound_effect` | JSONB list | `H_GAME_AUDIO_AVAILABILITY` - which parts have sound effects |
| `h_presentation` (H 演出形式) | JSONB list | `H_GAME_H_PRESENTATIONS`: `靜態`, `動態`, `間接互動`, `直接互動`, `null`, `unknown` - `null` and `unknown` are options the owner picks, stored as those strings - not the column's null |
| `art_style` | JSONB list | `H_GAME_ART_STYLES`: `2D`, `2.5D`, `3D`, `Pixel`, `Live2D`, `Live-action-like`, `Live-action` - what the game looks like; `h_presentation` is how the H scenes are delivered, and the two are recorded independently |
| `h_art_style` (H 演出 art style) | JSONB list | `H_GAME_H_ART_STYLES`: `2D`, `Live2D`, `2.5D`, `3D模型`, `Pixel`, `Live-action-like`, `Live-action`, `null`, `unknown` - what the H scenes look like, beside `art_style`, which is the whole game's look |
| `platform` | JSONB list | `H_GAME_PLATFORMS`: `Steam`, `DLsite`, `Nintendo`, `Other` - hand-set, never filled from IGDB, and not Game's `game_platform` tag field |
| `all_cg` | string | `GAME_COMPLETION_FLAGS`, as Game's `all_endings` |

Each is a fixed choice
([R08](../business-logic/R08-fixed-choices-and-options.md#fixed-choice-fields-checked-against-their-list);
[options.md](../options.md#fixed-choice-fields-refused-on-change)). A list is de-duplicated and kept in vocabulary order, with any
stored value off the list after the listed ones; `[]` is kept as an answer ("none
of these") and differs from null. The Sheets parser keeps only known values
and logs the rest rather than failing the tab. Game columns h_game does not
have: `hours_played`, `metacritic_score`, `metacritic_user_score`,
`all_achievements`, `all_collected`.

An h-game's tag fields are five, each a gated vocabulary hidden whole from a
session that cannot see h-game: **Genre** (`h_game_genre`, `H Game Genre`),
**Theme** (`h_game_theme`, `H Game Theme`), and the three H genres shared
with h-comic and hentai (`h_genre_plot`, `h_genre_appearance`,
`h_genre_relation`). Genre and theme are h-game's own, separate from game's
`game_genre` / `game_theme` (`Game Genre` / `Game Theme`, game alone), so an
h-game never shares a genre value or its usage count with a game. All five
are hand-entered: IGDB tags an h-game with nothing, since none of the five
has an alias to resolve an IGDB name through, and DLsite writes no genre. A
value typed into the form that its vocabulary lacks is created on save, as
on every tag field ([options/credits-and-tags.md](../options/credits-and-tags.md#credit-roles-and-tag-fields-apputilscredit_rolespy)).

## Book unit structure (`book_unit`, `BOOK_UNIT_KINDS_BY_TYPE`)

A book is not one flat progress counter — it optionally holds `book_unit`
child rows (volume / arc / story / chapter), and `book.type` decides which
kinds it holds - the kinds the editor (`BookUnitsEditor`) offers, and the
kinds the server accepts on a unit a save changes, or on every unit when the
type changes ([R12](../business-logic/R12-personal-tracking.md#book-units-volumes-arcs-stories-chapters)):

| `book.type` | Kinds offered | Structure |
|---|---|---|
| `輕小說` | `volume` | Volumes only, for display (subtitles, per-volume remarks). Progress is tracked flat via `vol_fin` / `vol_total_original` / `vol_total_tw` — volume rows never feed those columns. Counts **nothing else**: see "Volume-only types" below. |
| `小說` | `volume` | Same as 輕小說. |
| `網路小說` | `arc` | Two-stage progress: `arc_fin` (arcs fully finished) and `ch_fin_in_arc` (chapters into the current arc). The reader's `ch_fin` is derived from the arc rows' `ch_count` on every write; `arc_total` and `ch_total` are typed or filled, never derived — see `app/services/domain/book_units.py` and [R12](../business-logic/R12-personal-tracking.md#book-progress-through-arcs-and-chapters). |
| `短篇集`, `指南/設定集`, `其他` | `volume`, `story`, `chapter` | Free-form structure for entries that fit neither pattern; `story` and `chapter` rows are display-only, the same as `volume`. The three types share one rule set. |

## Which counter a book shows

`progress_display` picks the counter; the dropdown that sets it is built per
entry by `progressDisplayOptions(book)` (`frontend/src/lib/bookUnits.js`),
never from a flat list, so a book is only ever offered a counter it can
actually render:

| `book.type` | Offered | Not offered |
|---|---|---|
| `輕小說`, `小說` | Default, `vol_original`, `vol_tw` | every chapter and arc counter |
| `網路小說` | Default, `ch` — plus `arc` and `arc_ch` **once the entry has arc rows** | every volume counter |
| `短篇集`, `指南/設定集`, `其他`, unset | Default, `vol_original`, `vol_tw`, `ch` | the arc counters (only 網路小說 holds arc rows) |

The five counters render as:

| Value | Tracker row | Cover rule |
|---|---|---|
| `vol_original` / `vol_tw` | `Volumes`, editable | `Volumes 3 / 11 · 27%` |
| `ch` | `Chapters`, editable. On a book with arc rows `ch_fin` is derived from them, so a typed or stepped total is folded into the arc cursor (`arcCursorForChapters`) and the row is marked "from arcs" | `Chapters 21 / 87 · 24%` |
| `arc` | `Arcs`: `arc 7 / 8 · 倒吊人` — the arc being read (typable), its name, and the arc count. Stepping closes or reopens a whole arc and resets `ch_fin_in_arc`; typing an arc starts at its beginning | `Arcs 6 / 8 · 75%` (arcs *finished*) |
| `arc_ch` | `Arc / Chapter`: the arc being read and the chapters read inside it, both typable, with a chapter stepper | `Chapters`, the derived absolute pair |

Every `arc_ch` display - the tracker row, the dashboard card and the library
card's progress line (`getBookProgress`) - names **the arc being read**, not
the arcs finished, through `arcProgressView` (`lib/bookUnits.js`): arc
`arc_fin + 1`, with `ch_fin_in_arc` chapters read in it. With every recorded
arc finished and nothing read past them it shows the last arc, complete
(`arc 8 · 90/90`); chapters read past the last recorded arc show as the arc
after it, of unknown length (`arc 9 · 6/?`). A typed arc and chapter go back
through `arcCursorFromView`: a typed arc starts at its beginning, and a typed
chapter stays in the arc shown and carries past its end as the stepper does.

`countsVolumes()` is the volume-side counterpart of `countsChapters()`, and
the two are deliberately asymmetric. Chapters on a light novel are
*meaningless*, so the server clears them. Volumes on a web novel are merely
*not the counter in use* — a web novel can get a print run later — so for
`網路小說` the columns are kept untouched and only hidden: no Volumes tracker row,
no volume inputs in the Add and Modify forms. Change the type back and the
numbers are still there.

An override the type cannot render is ignored. `effectiveProgressDisplay()`
falls back to the derived mode when the stored value is not in that entry's
option list — a `網路小說` row still holding `vol_tw` after a type change or a
Pull, say. The select still *shows* the stored value (appended by
`withLegacyProgressDisplay`, labelled `(legacy)`) so it is visible rather
than silently swapped, but nothing renders a row for it.

## Volume-only types

A type whose only allowed kind is `volume` — `輕小說` and `小說` — counts
volumes and nothing else. Its `arc_total`, `ch_total`, `arc_fin`, `ch_fin` and
`ch_fin_in_arc` are not empty, they are *meaningless*, so nothing renders or
edits them: no chapter row in `BookTrackerBlock`, no chapter total on the
cover rule (it counts volumes instead), and no arc/chapter inputs in the Add
and Modify forms.

The rule is enforced where the data is, not only in the UI.
`derive_book_catalog()` and `derive_book_list()` clear those five columns for these types on every
write path — the forms, the tracker's inline PATCH, Pull, Fill and Calculate —
so a value cannot come back in through any of them, including a sheet that
still carries one. Arc rows arriving from a Pull are ignored for derivation and
listed by the Book Totals and Unit Rows check; the editor cannot create them.

The type list is `BOOK_VOLUME_ONLY_TYPES` (`app/utils/constants.py`), derived
from `BOOK_UNIT_KINDS_BY_TYPE` rather than typed a second time, and mirrored
in `frontend/src/lib/bookUnits.js` as `countsChapters()`. An unset or
unrecognised type is *not* volume-only: it keeps its chapter pair, on both
sides.

Every unit also carries the reader's own `my_rating`, on the same S..F
scale as the book's - a per-volume or per-arc grade - and the reader's own
`remark`, both kept per account in `user_book_unit_rating` rather than on
the unit. A holder of `self.list` sets both on the detail page, from a rating
select and a remark field beside each unit, through
`PUT /api/me/book-units/{unit_id}`; the catalogue editor (`BookUnitsEditor`)
and the book's `units` write carry neither. The rating is independent:
nothing derives from it, and the book's own rating stays hand-set.

Every unit, of every kind, may also carry its own `release_date_jp` and
`release_date_tw` and a cover. The dates are entered by hand in the Units
section, and there is no per-unit release status: a unit is upcoming while
either date is still ahead, which is what puts it on Future Releases under
its book. The cover is attached through the image library (owner type
`book-unit`) from the same row, once the unit has been saved.

Manga has no unit table. What it records about volumes still to come is its
next volume's `next_vol_release_date_jp` and `next_vol_release_date_tw`,
edited by hand on the manga form and shown on its detail page.

Only `arc` rows are authoritative for derivation; every other kind is
enrichment shown on the detail page via `display_key` (`unit_display_key` /
`unitDisplayKey`: an explicit `unit_key`, or a generated `"Vol 1"`/`"Arc 2"`
style label). Vocabulary source and drift guard: [options/constants.md](../options/constants.md#book-unit-kinds-apputilsconstantspy).
