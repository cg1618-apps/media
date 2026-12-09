# Entry types and grouping tiers

Last verified: 2026-12-09

## What this is for

Everything in the tracker is either a **media entry** (one anime season, one movie, one comic run...) or a **grouping tier** that holds entries together. This page explains what each tier is for, what each of the twelve media types is for, and then lays out — in one matrix — what each media type does and does not support (status vocabulary, progress unit, external source, plan/rewatch scopes, size buckets, notes, pipelines, duplicate rule). Column-by-column table schemas live in [data-model.md](data-model.md); derivation and checking rules live in [business-rules.md](business-rules.md). This page links to them rather than repeating them.

## The grouping tiers

The hierarchy is `Collection → Franchise → Series → entry`. Only Franchise is (nearly) mandatory; the other two are optional.

| Tier | Table | What it is for | Type? | Parent | Detail route |
|---|---|---|---|---|---|
| Collection | `collection` | Optional umbrella over several *distinct* franchises that share an IP or creator (the model docstring's examples: "Marvel" over MCU / X-Men / Spider-Man, "Type-Moon" over Fate/stay night / Tsukihime / Kara no Kyoukai). No derivation and no stats; Find Duplicates flags two collections sharing a name. Entries never point at a collection directly — only through `Franchise.collection_id`. | no | — | `/collection/:system_id` |
| Franchise | `franchise` | "Top-level media franchise entity. Groups related series and individual entries." Every entry resolves to a franchise; if a form or sheet row names one that does not exist, it is **auto-created** (see below). | `franchise_type` | `collection_id` (nullable, `ON DELETE SET NULL`) | `/franchise/:system_id` |
| Series | `series` | "Intermediate grouping layer. Links individual entries to a parent Franchise." A series has **no type** and **no `collection_id`**. It always names its franchise, by id, and shares no name with another series of that franchise; a series name typed for a media entry is matched within the media entry's franchise and created there when none matches ([business-rules.md](business-rules.md#every-series-belongs-to-a-franchise-under-a-name-of-its-own)). `anime_movies` has no `series_id` column at all. | no | `franchise_id` | `/series/:system_id` (no library page) |

Library pages exist for collection (`/library/collection`) and franchise (`/library/franchise`); series has none.

### `franchise_type` values

Two lists exist on purpose (see the comment above `FRANCHISE_TYPES` in `app/utils/constants.py`, Ruling R10 of the options redesign):

| Where | Values |
|---|---|
| `FranchiseType` enum (backend logic, auto-creation) | `"Movie"`, `"TV"`, `"Cartoon"`, `"Comic"`, `"Anime"`, `"Manga"`, `"Book"`, `"Game"`, `"H-Comic"`, `"H-Game"`, `"Hentai"` |
| `FRANCHISE_TYPES` tuple (what `/api/constants` serves to the dropdown) | `"Anime"`, `"Manga"`, `"Anime Movie"`, `"TV"`, `"Movie"`, `"Cartoon"`, `"Comic"`, `"Book"`, `"Game"`, `"H-Comic"`, `"H-Game"`, `"Hentai"` |

A franchise may carry a comma-separated list of types; duplicate detection buckets it under each one. Anime franchises are `"Anime"` and manga franchises `"Manga"`, matching the media types; a franchise holding both carries both. The two together are the **AniManga** group (`ANIMANGA_FRANCHISE_TYPES` in `frontend/src/config/fieldOptions.js`), which the statistics and the favourite AniManga franchises grid count as one; it is not a franchise type. `"ACG"` is not a franchise type either: Pull splits one restored from an older sheet into `"Anime"` and/or `"Manga"` by what the franchise holds ([business-rules.md](business-rules.md)).

#### Franchise families (`FRANCHISE_FAMILY_FOR_TYPE`, `app/utils/constants.py`)

Franchise types fall into **families**: `H-Comic`, `Hentai` and `H-Game` are
the `restricted` family (`RESTRICTED_FAMILY`), and every type the map does not
list is `mainstream`. An untyped franchise is mainstream. Families are kept
apart in both directions:

- **A franchise spans one family.** A `franchise_type` mixing two
  (`"Anime, H-Comic"`, `"Manga, Hentai"`, `"Anime, H-Game"`, `"Game, H-Game"`) is
  refused (422) on create, update and patch (`check_franchise_type_family`),
  and so is retyping a franchise into another family than an entry it holds
  (`check_franchise_entries_family`). Any list of the three restricted types -
  `"H-Comic, Hentai"`, `"H-Comic, H-Game"`, `"H-Comic, Hentai, H-Game"` - is
  one family and is accepted: an h-comic and its hentai adaptation share a
  franchise the way a manga and its anime do, and one doujin franchise holds
  fan-made h-comics, hentai and h-games together.
- **An entry sits in a franchise of its own family.** An entry's family is the
  family of the type it stamps (`FRANCHISE_TYPE_FOR` below). The name resolver
  matches an entry only against franchises of its family - so an h-comic, a
  hentai or an h-game named "Fate" never attaches to the mainstream Fate
  franchise, a manga or a game named "Fate" never attaches to an `H-Comic`,
  `Hentai` or `H-Game` one, and a restricted entry attaches to a restricted
  franchise of its name whichever of the three types that franchise is: a
  hentai named after an h-comic joins that h-comic's franchise, and an h-game
  named like an existing `H-Comic` or `Hentai` franchise joins it rather than
  creating an `H-Game` one. A `franchise_id` naming a franchise of another
  family is refused (422) on create and update for every media type, and in a
  tracker PATCH body too, although PATCH does not otherwise write
  `franchise_id` (`check_entry_franchise_family`,
  `app/services/domain/hierarchy.py`, run by the router factory).
- **Labels.** A franchise carries the content label of each gated type in
  its type list - `H-Comic` brings `h-comic`, `H-Game` brings `h-game`,
  `Hentai` brings `hentai`, and a franchise typed `"H-Comic, Hentai, H-Game"`
  carries all three - attached on auto-create and whenever a franchise is created
  or updated with that type (`app/services/domain/gated_labels.py`).
- A series is not segregated: it names its parent whatever that parent's
  type.

### Auto-created franchise type per media (`FRANCHISE_TYPE_FOR`, `app/services/domain/hierarchy.py`)

| Media / owner key | Stamped `franchise_type` |
|---|---|
| `"anime"` | `FranchiseType.ANIME` (`"Anime"`) |
| `"anime-movie"` | `FranchiseType.ANIME` (`"Anime"`) |
| `"series"` | `FranchiseType.ANIME` (`"Anime"`) |
| `"movie"` | `FranchiseType.MOVIE` (`"Movie"`) |
| `"tv-show"` | `FranchiseType.TV` (`"TV"`) |
| `"cartoon"` | `FranchiseType.CARTOON` (`"Cartoon"`) |
| `"manga"` | `FranchiseType.MANGA` (`"Manga"`) |
| `"book"` | `FranchiseType.BOOK` (`"Book"`) |
| `"comic"` | `FranchiseType.COMIC` (`"Comic"`) |
| `"game"` | `FranchiseType.GAME` (`"Game"`) |
| `"h-comic"` | `FranchiseType.H_COMIC` (`"H-Comic"`), labelled `h-comic` on creation |
| `"h-game"` | `FranchiseType.H_GAME` (`"H-Game"`), labelled `h-game` on creation |
| `"hentai"` | `FranchiseType.HENTAI` (`"Hentai"`), labelled `hentai` on creation |

Resolution rule (module docstring): a UUID passes through; a non-empty string is looked up case-insensitively across all five franchise name columns, a fragment of the comma-separated `franchise_name_alt` matching on its own; a blank cell falls back to the entry's own titles; nothing found creates a franchise with the type above and whatever names were available.

**Every media entry belongs to a franchise.** A media entry's Add (`POST`) and Modify (`PUT`) name it by id and refuse a save that would leave none (422, "Franchise is required."), on every type; the Add and Modify pages refuse it first with the same words, and a franchise typed there is matched or created before the save. The name search above serves Pull, which runs it for every entry-tab row, and a `PATCH` whose body names `franchise_id`; since every media entry has a name (below) there is always a name to create a franchise from. An entry ends up without one only when its franchise is deleted with Cascade Delete unticked on the Delete page, or with Cascade Delete ticked by an editor the media entry is hidden from: `media.franchise_id` is `ON DELETE SET NULL`, so the entry is kept with no franchise. The Control Center's **Media Entries and Series Without a Franchise** check lists every such media entry across the twelve types, and every series left the same way, each linked to its Modify page, and ([business-rules.md](business-rules.md#every-entry-belongs-to-a-franchise)).

## The twelve media types

Media-type keys are the hyphenated values in `MEDIA_TABLES` (`app/utils/media_resolver.py`); they are what `plan_next`, `media_relation`, `order_item`, `note`, `quote` and `meme` store as a discriminator. Router/registry names use underscores (`anime_movie`, `tv_show`).

| Key | Table | Model docstring / purpose |
|---|---|---|
| `anime` | `anime` | One Japanese animation entry per season/cour or per OVA/special/movie-format release. `airing_type` is one of `"TV"`, `"ONA"`, `"OVA"`, `"OAD"`, `"Special"`, `"Movie"` (enum) — the dropdown adds `"Other"`. `original_or_remake` is `"Original"` (the default) or `"Remake"` (`ANIME_ORIGINAL_OR_REMAKE`), a column beside `is_main` and never empty. |
| `anime-movie` | `anime_movies` | A theatrical anime film tracked in its **own table**, with MAL metadata and no series link. |
| `movie` | `movies` | "Live-action and animated movie entries." `movie_type` is `"Reality"` or `"Animation"`. |
| `tv-show` | `tv_shows` | "Live-action and scripted TV show entries." One entry per season (`season_part`). `airing_type` is `"TV"` (the default) or `"Special"`. |
| `cartoon` | `cartoons` | "Western animated TV show entries." `airing_type` is one of `"TV"`, `"Movie"`, `"Special"`. |
| `manga` | `manga` | "Manga, manhwa, and manhua entries." |
| `book` | `book` | "Books: light novels, novels, web novels, short-story collections, guides and setting books." `type` is `"輕小說"`, `"小說"`, `"網路小說"`, `"短篇集"`, `"指南/設定集"` or `"其他"`. Two release dates, `release_date_jp` (the original's) and `release_date_tw` (the Taiwanese edition's), as anime has, plus `end_date`. Statistics' **Novel** section counts only the novel types, `輕小說`, `小說`, `網路小說` and `短篇集`. |
| `comic` | `comic` | "Western comic runs, Marvel-focused. One entry is one numbered run." Events and eras are not entries: an event is a `comic_event` tag on the runs it touches. `comic_type` is `"Ongoing"`, `"Limited"`, `"One-Shot"` or `"Annual"`. |
| `game` | `games` | One **purchasable**, not one work: `game_type` is `"Base Game"`, `"DLC"`, `"Expansion"` or `"Bundle"`, and a DLC is a row in this same table with a `base_game_id`. `is_main` is `"Main"`, `"Remake"` or `"Remaster"` (`GAME_IS_MAIN`, not the other types' 本傳 / 外傳 list), a label independent of `game_type` and of the relation kinds. Ownership is not a column - it is derived from the `game_copy` rows. A game also owns a **choice graph** - the blocks (parts) of its branching story and the choices and conditions that lead from one to the next, with each player's own done marks and notes - in three tables of its own ([systems/game-choices.md](systems/game-choices.md)). |
| `h-comic` | `h_comic` | Adult comics, seen in the `unrestricted` access mode only. One table, two variants keyed on `region` (`"JP"` or `"KR"`, required): the columns a region does not use are cleared on every write path (see "H-Comic regions" below). A **gated type** - every entry carries the `h-comic` content label ([authorization.md](authorization.md)). Its `animation_status` is derived from hentai adaptations when it has any (see "H-Comic animation status" below). |
| `h-game` | `h_game` | Adult games, seen in the `unrestricted` access mode only: to `game` what `h-comic` is to `manga`. One purchasable per row as for game (`game_type`, `is_main`, a `base_game_id` self-FK for DLC), with Game's fill plus DLsite, purchase records (`game_copy`), the choice graph and note sections. Its own fields: `playstyle`, `all_cg`, `language_availability`, `dialogue_audio`, `sound_effect`, `h_presentation`, `h_art_style`, `platform`, `dlsite_link_jp` / `_tw` (see "H-Game fields" below). A **gated type** - every entry carries the `h-game` content label. |
| `hentai` | `hentai` | Adult anime, seen in the `unrestricted` access mode only. Tracked like a cartoon - `ep_total` on the entry, `ep_fin` on the viewer's list row, no `ep_previous` or `ep_special` - and a `PATCH` that steps `ep_fin` up to `ep_total` finishes it; orders still treat an entry as whole. `source_material` is `"Original"`, `"Manga"`, `"Novel"` or `"Game"`; `originality` reuses h-comic's `原版` / `同人`; `airing_status` is anime's vocabulary. A **gated type** - every entry carries the `hentai` content label. Credits anime's studio and director and h-comic's author, so the writer of the h-comic a hentai adapts is one person on both. Cast like anime, seiyuu included. No notes section of its own. |

All twelve have their own router under `app/routers/` and a detail page in `frontend/src/App.jsx`. H-Comic's, H-Game's and Hentai's library and detail routes are gated: they, their nav rows and every other surface of each type in the SPA are drawn only for a session that can see that type ([frontend/components.md](frontend/components.md#gated-media-types)).

### Names

Every entry of every type has **at least one name**: a non-blank value in any one of its type's name columns, the model's `_name_fields`.

| Types | Name columns |
|---|---|
| `movie`, `tv-show` (`tv_name_*`), `cartoon`, `comic` | `_name_en`, `_name_cn`, `_name_alt` |
| `anime`, `anime-movie`, `manga`, `book`, `game`, `hentai`, `h-game` | `_name_en`, `_name_cn`, `_name_roman`, `_name_jp`, `_name_alt` |
| `h-comic` | `_name_en`, `_name_cn`, `_name_alt`, `_name_jp`, `_name_kr` - both region names, whichever the region shows |

The columns stay nullable and the database has no CHECK; the rule is enforced in code. `POST`, `PUT` and `PATCH` on every type refuse a write whose result has no name with **422** ("A Movie entry needs at least one name.", "An H-Comic entry ..."), checked once for all twelve by the router factory (`_check_names`); Pull skips and reports an entry-tab row with no name; and the `media` sync's flush hook raises for a nameless entry written any other way. Modify checks the same columns before sending; the Add page keeps each tab's own, stricter required name (CN or EN on most types). A database holding a nameless entry is refused by migration `n1a2meless3` until each is named. Since no entry is nameless, nothing shows a placeholder for one: `media.display_name` is always a real name. The whole rule is in [business-rules.md](business-rules.md#every-entry-needs-at-least-one-name).

### H-Comic regions (`REGION_CLEARS`, `app/services/domain/h_comic.py`)

| Column | JP | KR |
|---|:-:|:-:|
| `h_comic_name_jp` / `h_comic_name_kr` | the JP name | the KR name (the other region's name is kept, not cleared - a name is harmless) |
| `originality`, `animation_status`, `series_number`, `page_total` | ✓ | cleared |
| `ch_total`, `ch_behind` | cleared | ✓ |
| every account's highlight group order (`user_highlight_group_order`) | deleted | ✓ |
| the reader's `page_fin` (`user_media_list`) | ✓ | cleared |
| the reader's `ch_fin` (`user_media_list`) | cleared | ✓ |

The clears run in the registry's `progress_hook` / `progress_hook_list`, which the router factory calls on create, update and the tracker PATCH; Pull and Calculate run `enforce_h_comic_invariants` over the whole table instead (and `enforce_gated_label_invariants` for the label) ([data-actions.md](data-actions.md)). An entry with no region clears nothing. Only a KR entry takes the `h_comic_highlights` notes section.

### H-Comic animation status (`attach_animation_status`, `app/services/domain/h_comic.py`)

A JP h-comic's `animation_status` is **derived at read time** when the entry
has one or more `adaptation` relations from a hentai - the row
`hentai -adaptation-> h-comic`, read "the hentai is the Adaptation of the
h-comic" ([systems/relations.md](systems/relations.md)). A row the other way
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

### H-Game fields (`app/services/domain/h_game.py`)

The fixed-choice fields carry closed vocabularies from `app/utils/constants.py`
([options.md](options.md)), not system options:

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

Each is a fixed choice, checked only where a save changes it
([options.md](options.md#fixed-choice-fields-refused-on-change)): on Add every
value sent, on Modify, the catalogue PATCH and the tracker each value the
save adds, and a value off its list is a 422 naming the field, the value and
the list. A list is de-duplicated and kept in vocabulary order, with any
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
on every tag field ([options.md](options.md#credit-roles-and-tag-fields-apputilscredit_rolespy)).

### Book unit structure (`book_unit`, `BOOK_UNIT_KINDS_BY_TYPE`)

A book is not one flat progress counter — it optionally holds `book_unit`
child rows (volume / arc / story / chapter), and `book.type` decides which
kinds it holds - the kinds the editor (`BookUnitsEditor`) offers, and the
kinds the server accepts on a unit a save changes, or on every unit when the
type changes ([business-rules.md](business-rules.md#a-books-units-fit-its-type)):

| `book.type` | Kinds offered | Structure |
|---|---|---|
| `輕小說` | `volume` | Volumes only, for display (subtitles, per-volume remarks). Progress is tracked flat via `vol_fin` / `vol_total_original` / `vol_total_tw` — volume rows never feed those columns (Decision B). Counts **nothing else**: see "Volume-only types" below. |
| `小說` | `volume` | Same as 輕小說. |
| `網路小說` | `arc` | Two-stage progress: `arc_fin` (arcs fully finished) and `ch_fin_in_arc` (chapters into the current arc). The reader's `ch_fin` is derived from the arc rows' `ch_count` on every write; `arc_total` and `ch_total` are typed or filled, never derived — see `app/services/domain/book_units.py` and [business-rules.md](business-rules.md). |
| `短篇集`, `指南/設定集`, `其他` | `volume`, `story`, `chapter` | Free-form structure for entries that fit neither pattern; `story` and `chapter` rows are display-only, the same as `volume`. The three types share one rule set. |

### Which counter a book shows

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

### Volume-only types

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
deleted by the migration; the editor cannot create them.

The type list is `BOOK_VOLUME_ONLY_TYPES` (`app/utils/constants.py`), derived
from `BOOK_UNIT_KINDS_BY_TYPE` rather than typed a second time, and mirrored
in `frontend/src/lib/bookUnits.js` as `countsChapters()`. An unset or
unrecognised type is *not* volume-only: it keeps its chapter pair, on both
sides. Migration `v1o2l3o4n5l6` cleared the historical values once — it is not
reversible, since nothing else records what `ch_total` was.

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
style label). Vocabulary source and drift guard: [options.md](options.md#book-unit-kinds-apputilsconstantspy).

## Common points of confusion (from CLAUDE.md)

- **Anime Movie is not the same as Anime with `airing_type` "Movie".** Anime Movie has its own table `anime_movies`; an anime with `airing_type = "Movie"` lives in `anime`. "Anime Movie" almost always means the `anime_movies` rows.
- **"Reality franchise"** means a franchise whose type is "TV or Movie".
- **"Group"** usually means the grouping tiers collectively — collection, franchise, series — as opposed to individual media entries.

## Capability matrix

### Status, names, progress, source

| | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | `hentai` |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| Status column | `watching_status` | `watching_status` | `watching_status` | `watching_status` | `watching_status` | `reading_status` | `reading_status` | `reading_status` | `playing_status` | `reading_status` | `playing_status` | `watching_status` |
| Status vocabulary | `WatchStatus` | `WatchStatus` | `WatchStatus` | `WatchStatus` | `WatchStatus` | `ReadStatus` | `ReadStatus` | `ReadStatus` | `PlayStatus` | `ReadStatus` | `PlayStatus` | `WatchStatus` |
| Default status | `"Might Watch"` | `"Might Watch"` | `"Might Watch"` | `"Might Watch"` | `"Might Watch"` | `"Might Read"` | `"Might Read"` | `"Might Read"` | `"Might Play"` | `"Might Read"` | `"Might Play"` | `"Might Watch"` |
| Display name (model `display_name`, the display order) | CN → EN → Roman → Alt → JP | CN → EN → Roman → Alt → JP | CN → EN → Alt | CN → EN → Alt | CN → EN → Alt | CN → EN → Roman → Alt → JP | CN → EN → Roman → Alt → JP | **EN → CN → Alt** (the sort order) | CN → EN → Roman → Alt → JP | CN → EN → Alt → JP → KR | CN → EN → Roman → Alt → JP | CN → EN → Roman → Alt → JP |
| Name order in `NAMING_CONFIGS` (frontend) | cn, en, jp, roman, alt | cn, en, jp, roman, alt | cn, en, alt | cn, en, alt | cn, en, alt | cn, en, jp, roman, alt | cn, en, jp, roman, alt | cn, en, alt | cn, en, jp, roman, alt | cn, en, jp, kr, alt - the naming card shows the entry's own region's name only | cn, en, jp, roman, alt | cn, en, jp, roman, alt |
| Progress columns | `ep_fin` / `ep_total` (+ `ep_previous`, `ep_special`), `time_fin` | `time_fin` only (one sitting) | `time_fin` only (one sitting) | `ep_fin` / `ep_total`, `time_fin` | `ep_fin` / `ep_total`, `time_fin` | `ch_fin` / `ch_total`, `vol_fin` / `vol_total`, `vol_fin_page` | `ch_fin` / `ch_total` / `ch_fin_in_arc` (`ch_fin` derived from `book_unit` arc rows, `ch_total` never; cleared outright on `輕小說` and `小說`), `vol_fin` / `vol_total_original` / `vol_total_tw` (never derived), `arc_fin` / `arc_total`, `progress_display`, `units` | `issue_fin` / `issue_total` | No fraction at all: `hours_played` plus **five independent completion axes** - `completion_level`, `all_endings`, `all_achievements`, `all_collected`, `achievements_earned` / `achievements_total`. Nothing is derived from anything, including `all_achievements` from the counts. The middle three carry GAME_COMPLETION_FLAGS, so a game with no endings or no achievement list answers `Inapplicable` rather than leaving the axis blank. | `page_fin` / `page_total` (JP) or `ch_fin` / `ch_total` (KR), plus `ch_behind` (KR, hand-set: chapters behind the official source). The other region's pair is cleared on every write | Game's completion axes without the dropped ones: `completion_level`, `all_endings`, `all_cg`, `achievements_earned` / `achievements_total`. No `hours_played`, no `all_achievements` / `all_collected` | `ep_fin` / `ep_total`, `time_fin`, as cartoon - no `ep_previous` or `ep_special` |
| Other status column | `airing_status` | `release_status` (`FILM_RELEASE_STATUSES`), plus `release_type` (Cinema / ONA / Other) | `release_status` (`FILM_RELEASE_STATUSES`) | `airing_status` | `airing_status` | `serialization_status` | `serialization_status` | `serialization_status` | `release_status` | `serialization_status` (`H_COMIC_SERIALIZATION_STATUSES`), plus `animation_status` (JP, hand-set) | `release_status` | `airing_status` (`AiringStatus`) |
| External id / link | `mal_id` / `mal_link` (Tenrai) | `mal_id` / `mal_link` (Tenrai) | `imdb_id` / `imdb_link` (TMDB + OMDb) | `imdb_id` / `imdb_link` (TMDB + OMDb) | `imdb_id` / `imdb_link` (TMDB + OMDb) | `mal_id` / `mal_link` (Tenrai) | `mal_id` / `mal_link` (Tenrai) | `comicvine_id` / `comicvine_link` (Comic Vine) | `igdb_id` / `igdb_link` (IGDB), plus `steam_appid` / `steam_link` (Steam) — the appid is normally adopted from IGDB's `external_games` and is what Steam and the derived SteamDB link both key off | `mal_id` / `mal_link` (Tenrai) | `igdb_id` / `igdb_link` (IGDB) and `steam_appid` / `steam_link` (Steam), as game, plus `dlsite_link_jp` / `dlsite_link_tw` (DLsite: release date, studio and cover, keyed by the product id in the link); the cover comes DLsite, then Steam's capsule, then IGDB, then Steam's header image | `mal_id` / `mal_link` (Tenrai: airing status, release date and cover only) |
| Sources card heading | Where to Watch | Where to Watch | Where to Watch | Where to Watch | Where to Watch | Where to Read | Where to Read | Where to Read | **Where to Play** | Where to Read | **Where to Play** - the DLsite links render there beside Steam | Where to Watch |
| Access `main` platforms | baha, netflix, disney_plus, prime, bilibili, crunchyroll | (same as anime) + Cinema | netflix, disney_plus, prime, hbomax, apple_tv | netflix, disney_plus, prime, hbomax, apple_tv | netflix, disney_plus, prime, hbomax, apple_tv | none | none | none | **none** - a game is played on a platform, not watched on one: that is the `game_platform` tag field, and which copy was owned is `game_copy`. The Sources editor hides the access group for games | none seeded | none seeded; where it is sold is the `platform` column | none seeded |
| Reference `main` sources | official, twitter, anilist, wiki, fandom, keyframe_staff | (same as anime) | wiki | wiki | wiki | twitter, anilist, wiki, fandom | twitter, anilist, wiki, fandom | official, wiki, fandom | SteamDB (**derived**: `derive_steamdb_source` writes it from `steam_appid` in `game_post_processing`, so every entry in a run gets it and not only the queued ones; fill-only, so a hand-entered row wins), HowLongToBeat (**searched**: `autofill_hltb_source` keeps the one exact name match, else writes nothing; the same result fills the three `hltb_*` times), Metacritic (**fetched**: the url on Steam's `appdetails` answer, normalised), Official site, Wikipedia, Fandom wiki | none seeded | SteamDB (**derived**, as for game), HowLongToBeat and Metacritic (as for game) | none seeded |
| Publisher credit label (`credit_label("publisher", type)`) | 台灣代理商 | 台灣代理商 | — | — | — | 台灣出版社 | 台灣出版社 | 出版商 | 發行商 | — | — | — |
| Publisher sheet header (`sheet_column_for`) | `distributor_tw` | `distributor_tw` | — | — | — | `publisher_tw` | `publisher_tw` | `publisher` | `publisher` | — | — | — |
| Genre and label tag fields (Tier 2 `Genre Main` / `Genre Sub` / `Label`, one vocabulary each, shared) | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `label` only - its genres are `game_genre` / `game_theme` | — | — | — |
| Origin/exclusivity tag field | `exclusive_source` (single) | `exclusive_source` (single) | `original_source` (multi) | `original_source` (multi) | `original_source` (multi) | `serialization_platform` (multi) | `serialization_platform` (multi) | — | — | `original_source` (multi) - the KR official source | — | — |

Every progress column in the matrix above except `vol_fin_page` is a float on
every type - a viewer can be 2.5 episodes or 17.5 chapters in - and every
tracker's + and − go to the next whole number in that direction, stopping at
the total ([business-rules.md](business-rules.md#progress-numbers-are-floats)).

`time_fin` - **Paused at** - is the six watching types' playback position,
free text such as `1:10:00` or `14:35`, on the viewer's list row beside
`ep_fin`. It is not a counter: nothing derives from it, and it is cleared when
`ep_fin` goes up or down or the entry becomes Completed
([business-rules.md](business-rules.md#a-paused-position-is-cleared-by-progress)).

Six of the twelve credit a **publisher** - one `publisher` credit role, one
`publisher` entity table, six reader-facing labels. Movies, TV shows and
cartoons credit none. The label and the sheet header are independent: the
header is whatever that tab has always been called, while the label is what a
reader sees, and `_LABEL_OVERRIDES` in `app/utils/credit_roles.py` owns it.
Which publishers a type's picker offers is `publisher_scope`
(see [data-model.md](data-model.md#publisher_scope)), so a games publisher is
never suggested as an anime distributor. Anime Movie carries a
`distributor_tw` of its own.

Every type also gets `other` and `restricted` free-form access/reference
buckets on `media_source`. Every viewer gets `other`; `restricted` is gated
by the `sources_restricted` field group. Table and column detail: [data-model.md](data-model.md#media_source);
authorization: [authorization.md](authorization.md); the rule that decides
column vs. `media_source` row: [business-rules.md](business-rules.md).

Status values themselves are listed in [options.md](options.md). The frontend `MEDIA_CONFIG` (`frontend/src/config/mediaRegistry.js`) mirrors the status column as `statusField` and `statusType: "watch" | "read" | "play"` — the third case arrived with games.

### Pages

| | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | `hentai` |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| Library page | `/library/anime` | `/library/anime-movie` | `/library/movie` | `/library/tv-show` | `/library/cartoon` | `/library/manga` | `/library/book` | `/library/comic` | `/library/game` | `/library/h-comic` (gated) | `/library/h-game` (gated) | `/library/hentai` (gated) |
| Detail route | `/anime/:system_id` | `/anime-movie/:system_id` | `/movie/:system_id` | `/tv-show/:system_id` | `/cartoon/:system_id` | `/manga/:system_id` | `/book/:system_id` | `/comic/:system_id` | `/game/:system_id` | `/h-comic/:system_id` (gated) | `/h-game/:system_id` (gated) | `/hentai/:system_id` (gated) |
| API base (`MEDIA_CONFIG.apiEndpoint`) | `/api/anime` | `/api/anime-movie` | `/api/movies` | `/api/tv-shows` | `/api/cartoon` | `/api/manga` | `/api/book` | `/api/comic` | `/api/game` | `/api/h-comic` | `/api/h-game` | `/api/hentai` |
| Dashboard card on `/` (`Index.jsx`) | `DashboardCard` | none | none | `DashboardCard` | `DashboardCard` | `DashboardCard` (reading section) | `BookDashboardCard` | `ComicDashboardCard` | none | none | none | none |
| Choice graph (分歧 Choices card, `ChoiceGraphCard`) | — | — | — | — | — | — | — | — | yes | — | yes | — |

`/library/:type` is one page (`frontend/src/pages/library/Library.jsx`) that picks a config from `LIBRARY_CONFIGS` (`frontend/src/pages/library/configs/index.js`), which has twelve keys; `/library/h-comic`, `/library/h-game` and `/library/hentai` are each declared on their own route, behind their gates, and render the same page. The dashboard loads `anime`, `franchise`, `tv-show`, `cartoon`, `manga`, `book`, `comic` and `game` lists, plus `anime-movie` and `movie` for a signed-in member; those two have no card and appear only in the Coming Next block under the weekly schedule.

### Plan-next, rewatch, size buckets (`app/utils/plan_next_kinds.py`)

| | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | `hentai` |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| `ALLOWED_SCOPES["next"]` | `entry`, `series`, `franchise` | `entry` | `entry`, `series`, `franchise` | `entry`, `series`, `franchise` | `entry`, `series`, `franchise` | `entry` | `entry` | `entry`, `series` | `entry`, `series`, `franchise` | `entry` | `entry`, `series`, `franchise` | `entry` |
| `ALLOWED_SCOPES["rewatch"]` | `entry`, `franchise` | `entry` | `entry`, `series`, `franchise` | `entry`, `series`, `franchise` | `entry`, `franchise` | `entry` | `entry`, `series`, `franchise` | `entry`, `series` | `entry`, `series`, `franchise` | `entry` | `entry`, `series`, `franchise` | `entry` |
| Virtual plan flags (`PLAN_FLAG_FIELDS`) | `watch_next`, `to_rewatch` | `watch_next`, `to_rewatch` | `watch_next`, `to_rewatch` | `watch_next`, `to_rewatch` | `watch_next`, `to_rewatch` | `read_next`, `to_reread` | `read_next`, `to_reread` | `read_next`, `to_reread` | `play_next`, `to_replay` | `read_next`, `to_reread` | `play_next`, `to_replay` | `watch_next`, `to_rewatch` |
| Size buckets (`SIZE_THRESHOLDS`) | `12ep` (≤12), `24ep` (≤24), `30ep_plus` | none | `standalone` (1), `2_3movies` (≤3), `4movies_plus` | `1season`, `2season`, `3season_plus` | `1season`, `2season`, `3season_plus` | none | none | `1_3` (≤3), `4_10` (≤10), `11_plus` | none (deferred: hours, not counts, is the honest measure) | none | none | none |
| Measured against (`SIZE_MEASURE`) | `sum_ep_total` | — | `count` | `count` | `count` | — | — | `sum_issue_total` | — | — | — | — |
| Where the bucket lives | series/franchise maps | — | series/franchise maps | series/franchise maps | series/franchise maps | — | — | **the entry's own `issue_total`** | — | — | — | — |

Why the two scope maps differ (module comment): "anime and cartoon are queued by series too but rewatched one media entry or a whole franchise at a time, and books are reread at every tier though they are only ever queued one book at a time." A type has an entry-level rewatch flag if and only if `"entry"` is in its rewatch scopes (asserted at import).

Buckets are stored on franchise and series as two JSONB maps keyed by media type (`size_group_derived`, written by Calculate; `size_group_manual`, written by the admin and never touched by Calculate); manual wins. An entry's bucket is resolved at display time from its series, then its franchise — except comic, which buckets on its own `issue_total` (`app/services/domain/size_group.py`). Details and the Plan page: [systems/plan-next.md](systems/plan-next.md).

### Order range unit (`frontend/src/components/tracker/OrderGuide.jsx`)

| | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | `hentai` |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| From/to range offered (`supportsEpisodeRange`) | yes | no | no | yes | yes | no | no | yes | yes (by default — `game` is in neither set) | no - whole-only, like manga | no - whole-only, as the API treats it | no - whole-only: a step names the entry, never a range of its episodes |
| Unit label (`RANGE_UNITS`, default `"Ep"`) | `Ep` | — | — | `Ep` | `Ep` | `Ch` | `Ch` | `#` | `Ep` (the fallback; no game unit declared) | — | — | — |

`WHOLE_ONLY_TYPES = {"movie", "anime-movie", "manga", "book", "h-comic", "h-game", "hentai"}`: those steps always cover the work whole. On the backend a hentai step is whole too - `hentai` has no `_TOTAL_FIELDS` entry in `app/services/domain/order.py`. An unknown or null `media_type` keeps the range inputs. (The test file is `frontend/src/components/tracker/orderRange.test.js`; there is no `frontend/src/utils/orderRange.js`.) See [systems/orders.md](systems/orders.md).

### Fill / Replace pipelines (`app/services/pipelines/specs.py`)

| | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | `hentai` |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| Id extractor | `apply_extract_mal_id_anime` | `apply_extract_mal_id_anime` | `apply_extract_imdb_id` | `apply_extract_imdb_id` | `apply_extract_imdb_id` | `apply_extract_mal_id_manga_book` | `apply_extract_book_ids` (`apply_extract_mal_id_manga_book` then `apply_extract_openlibrary_id`) | `apply_extract_comicvine_id` | `apply_extract_game_ids` (IGDB then Steam) | `apply_extract_mal_id_manga_book`, as manga | `apply_extract_game_ids`, as game | `apply_extract_hentai_ids` (MAL, and the AniDB id, which nothing fetches) |
| Fill eligible when | `mal_id` set and missing values | `mal_id` set and missing values | `imdb_id` set and missing values | `imdb_id` set and missing values (a Special on `release_date`, `imdb_rating`, cover) | `imdb_id` set and missing values - every airing type; a Special (or any type other than TV and Movie) on `release_date`, `imdb_rating`, cover | `mal_id` set and missing values | `mal_link` set and missing MAL values, **or** `mal_link` unset and `openlibrary_id` set and missing Open Library values | `comicvine_id` set and missing values | `igdb_id` set and missing IGDB values, **or** a public IGDB link and no `igdb_id` (`needs_igdb_id_lookup`), **or** `steam_appid` set and Steam has written nothing yet, **or** the HowLongToBeat row or a time empty, a Latin name and no stored miss (`has_missing_values_hltb`) | `mal_id` set and `serialization_status`, `release_date`, `end_date` or the cover missing, or `ch_total` on a `完結` KR entry | as game | `mal_id` set and `airing_status`, `release_date`, `ep_total` or the cover missing |
| Fill function | `autofill_anime_from_mal` | `autofill_anime_movie_from_mal` | `autofill_movie_from_imdb` (TMDB only while a TMDB column is empty, OMDb only while the rating is; rating fill-only) | `autofill_tv_show_from_imdb`, as movie; TV the TV path, a Special routed by TMDB's Find to the movie, TV or episode path | `autofill_cartoon_from_imdb`, as movie; TV the TV path, Movie the movie path, anything else routed by TMDB's Find | `autofill_manga_from_mal` | `autofill_book_from_mal` / `autofill_book_from_openlibrary` (routed on `mal_link`) | `autofill_comic_from_comicvine` | `autofill_igdb_id_from_link`, `autofill_game_from_igdb`, `autofill_game_from_steam` (score and progress only where empty), `autofill_hltb_source` (link and times, the times only where empty), then Steam's library capsule as the cover when IGDB supplied none, else Steam's header image | `autofill_h_comic_from_mal` (Tenrai's manga record, no AniList or ratings), all fill-only | DLsite first, then game's, generalised over the table: IGDB writes only `studio` and h_game's columns - no tag, the genre and theme being hand-entered; Steam only prices and achievements; HowLongToBeat the link and the three times | `autofill_hentai_from_mal` |
| Pause between calls | `MAL_PAUSE` (1 s) | 1 s | none | none | none | 1 s | 1 s | `COMICVINE_PAUSE` (1 s) + hourly budget | `STEAM_PAUSE` (0.5 s) + Steam storefront budget | `MAL_PAUSE` (1 s) | as game | `MAL_PAUSE` (1 s) |
| After Fill and Replace (the type's Sync) | derive `ep_previous`, `run_sync_anime` | `run_sync_anime_movie` | `run_sync_movie` | `run_sync_tv_show` | `run_sync_cartoon` | `run_sync_manga` | `run_sync_book` | `run_sync_comic` | `run_sync_game` | `run_sync_h_comic` | `run_sync_h_game` | `run_sync_hentai` |
| Bulk Replace selects | rows with `mal_id` or `mal_link` | rows with `mal_id` or `mal_link` | rows with `imdb_id` or `imdb_link`, stalest `ratings_refreshed_at` first (never refreshed first); TMDB every time, OMDb within its daily quota | as movie | as movie, every airing type | rows with `mal_id` or `mal_link` | rows with `mal_id`, `mal_link`, `openlibrary_id` or `openlibrary_link` (no `mal_link` routes to Open Library, fill-only) | **no bulk Replace** (`replace_select=None`) | rows with `steam_appid`, `steam_link`, `igdb_id` or `igdb_link` (IGDB fill-only, then Steam) | rows with `mal_id` or `mal_link` | as game | rows with `mal_id` or `mal_link` |
| In Fill All / Replace All | yes / yes | yes / yes | yes / yes | yes / yes | yes / yes | yes / yes | yes / yes | **no / no** (`in_fill_all=False`, `in_replace_all=False`) | yes / yes | yes / yes | yes / yes | yes / yes |

`PIPELINES["game"]` fills from IGDB, Steam and HowLongToBeat. **Replace runs IGDB, Steam and HowLongToBeat, in Fill's order**, on game and h-game alike, so the detail page's Autofill can finish an entry that has only an IGDB link (Steam keys off the appid IGDB supplies). IGDB stays fill-only under Replace, as every type's source does outside its drifting scores: it has no drifting column, and overwriting would rewrite hand-shortened names, curated tags and chosen covers for no new information. Steam re-fetches the Metacritic score and this collection's own playtime and achievements, and HowLongToBeat the three completion times, all overwritten by Replace and written only where empty by Fill; the list prices are fill-only. An entry with only a public IGDB link has its `igdb_id` looked up by the link's slug first, in Fill and Replace alike. Bulk Replace selects IGDB-only entries too, and the Steam budget gates every entry, since IGDB can hand Steam an appid mid-entry. A save fetches nothing; the single-entry Replace that Add and Modify's Save & Replace call after it runs the whole Replace, so clearing IGDB-supplied tags or credits on an entry that still carries its `igdb_id` refills them there, but not on a plain Save. See [external-sources/README.md](external-sources/steam.md) for the full mapping, the request budget, and the `steam_progress_sync` lock.

`PIPELINES["h-comic"]` reads Tenrai's manga record - manga's endpoint and mapper - for the columns `h_comic` has: `serialization_status` (MAL's Not yet published as `未出`), `release_date` and `end_date` (fill-only), the cover (downloaded only when the entry has none), and `ch_total` on a KR entry once its serialization is `完結`. MAL reports no page count, so `page_total` is never filled, and there are no rating columns to write. Tenrai is its only source. Every run and the single-entry Replace end in `run_sync_h_comic`, which clears each region's unused columns, and `run_sync_gated_labels`, which keeps the `h-comic` label on every entry and every `H-Comic` franchise.

`PIPELINES["hentai"]` reads Tenrai's anime record - the same endpoint and mapper anime uses, which serves Rx titles - for **four fields and two links only**: `airing_status`, `release_date` and `ep_total` (fill-only; `ep_total` is MAL's `episodes`), the cover (downloaded only when the entry has none), and the `Official site` and `Twitter` reference `media_source` rows (added only where the entry has none). Names, studio, scores and AniList are not written. Tenrai is its only source: `anidb_id` is extracted from the hand-typed `anidb_link`, but nothing fetches from AniDB. Every run and the single-entry Replace end in `run_sync_hentai` (system options) and `run_sync_gated_labels`, which keeps the `hentai` label on every entry and every `Hentai` franchise.

`PIPELINES["h-game"]` is game's spec on the `h_game` table: the same gates, pacing and Replace, with `autofill_game_from_igdb` / `autofill_game_from_steam` generalised over the model. They write only what `h_game` has - IGDB the columns and the `studio` credit, never `publisher` and never a tag: `game_genre`, `game_theme`, `game_mode` and `game_platform` are game's alone, and h-game's own `h_game_genre` / `h_game_theme` are gated vocabularies with no aliases, so `autofill_game_from_igdb` skips all four on an h-game and creates no value from an IGDB name; Steam prices and achievements, never `hours_played` or a Metacritic score - and look the DLC parent up among h-games only. After a run, `run_sync_game` extracts the system options and `run_sync_gated_labels` keeps the `h-game` label on - h-game has no invariant pass of its own, since its vocabularies are checked on every write and its label is the only thing a restore could lose.

End-to-end pipeline behaviour: [data-actions.md](data-actions.md); the external services: [external-sources/README.md](external-sources/README.md).

### Duplicate rule key (`app/services/domain/duplicates.py`)

Every finder is the same rule: rows that agree exactly on the key **and** share at least one name (case-insensitive, via `get_all_names`, each fragment of an `*_alt` list a name of its own) are duplicates, transitively. A blank franchise or series counts as a value, so two media entries with no franchise are compared with each other.

| Finder | Key | Extra match |
|---|---|---|
| franchise | `franchise_type` (each comma-separated token separately) | — |
| series | `franchise_id` | — |
| collection | none | — |
| character | none | a franchise in common through the media entries each is cast in |
| `anime` | `franchise_id`, `series_id`, `airing_type`, `season_part` (lower-cased), `is_main`, `original_or_remake`, `ep_special` | — |
| `anime-movie` | `franchise_id`, `release_type` | — |
| `movie` | `franchise_id`, `series_id`, `is_main`, `movie_type` | — |
| `tv-show` | `franchise_id`, `series_id`, `season_part` (lower-cased), `is_main`, `airing_type`, `region` | — |
| `cartoon` | `franchise_id`, `series_id`, `season_part` (lower-cased), `is_main`, `airing_type` | — |
| `manga` | `franchise_id`, `series_id`, `is_main`, `region` | — |
| `book` | `franchise_id`, `series_id`, `is_main`, `region`, `type`, `version` | — |
| `comic` | `franchise_id`, `series_id` | a shared name **or** the same non-null `comicvine_id` |
| `game` | `franchise_id`, `series_id`, `game_type`, `is_main` | — |
| `h-comic` | `franchise_id`, `series_id`, `region`, `series_number` | — |
| `h-game` | `franchise_id`, `series_id`, `game_type`, `is_main`, `series_number` | — |
| `hentai` | `franchise_id`, `series_id`, `series_number` | — |

The separate Media Entries and Series Without a Franchise check (`GET /api/data-control/check/without-franchise`) lists every media entry and series with no franchise. Report keys in `find_all_duplicates` use underscores (`anime_movie`, `tv_show`, `h_comic`, `h_game`); hentai's is `hentai`. The rule text is in [business-rules.md](business-rules.md).

### Notes sections (`app/utils/note_sections.py`)

Sections every owner has (all twelve types plus `series`, `franchise`, `collection`): `remark`, `personal_notes`, `public_reviews`, `personal_reviews`, `resources`. The gated types are left out of the rest of the shared sections: `introduction`, `advantages`, `disadvantages`, `double_edged`, `analysis` and `questions` reach every owner but h-comic and hentai; `memes` every owner but h-comic, hentai and h-game; `quotes` every media type but those three. So an h-comic's or a hentai's 評論 card holds only 大眾評價 Public Reviews and 我的評價 Personal Reviews. Hentai has nothing else, so it appears in none of the columns below. The type-specific sections:

| Section key | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | series / franchise |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| `episode_comments` | x | | | x | x | x (label `各話評論 Chapter Comments`, locator "Chapter") | | | x (label `各章評論 Part Reviews`, locator "Chapter / Part") | |  | |
| `highlights` (kinds `神回`/`神片段`/`神篇章`) | x | | | | | | | | | |  | |
| `highlight_episodes` | | | | x (kinds) | x (kinds) | x (label `神回`, locator "Chapter(s)") | | | | |  | |
| `highlight_passages` | | | | | | | x | | | |  | |
| `highlight_moments` (label `神場景 Highlights`, locator "Chapter / Boss") | | | | | | | | | x | |  | |
| 攻略 group — `guide_notes` (`text`), `gameplay_systems`, `controls` (`structured`) | | | | | | | | | x | | x | |
| 攻略 group — `beginner` (`text_links`), `trivia` (`structured`) | | | | | | | | | x | |  | |
| 養成&流派 group — `stats_and_points`, `classes`, `skills`, `builds_and_styles`, `team_composition` (`structured`) | | | | | | | | | x | | x | |
| 物品 group — `weapons_and_gear`, `items`, `collectibles` (`structured`) | | | | | | | | | x | | x | |
| 圖鑑&名詞 group — `characters_guide`, `enemies`, `game_terms` (`structured`); for h-game also `geography` (nestable), which a game has in 世界觀 | | | | | | | | | x | | x | |
| 圖鑑&名詞 group — `player_terms` (`structured`) | | | | | | | | | x | |  | |
| 資源&工具 group — `mods_and_tools`, `guide_resources` (`structured`) | | | | | | | | | x | | x | |
| 劇情列表&任務 group — `story_list_main`, `story_list_side`, `story_list_character`, `story_list_event` (`structured`, nestable), `side_quests` (`structured`, nestable), `endings` (`structured`) | | | | | | | | | x | | x | |
| 世界觀 group — `lore`, `timeline`, `mysteries`, `story_other` (`text_links`), `story_terms`, `geography` (`structured`, nestable; above `timeline`) | | | | | | | | | x | |  | |
| NG 多周目 group — `ng_flow`, `ng_carried_over`, `ng_before_starting` (`structured`) | | | | | | | | | x | | x | |
| 待辦 group — `todo_now`, `todo_next`, `todo_later`, `todo_maybe` (`text_links`), `saves` (`structured`), all personal scope | | | | | | | | | x | | x | |
| `cinematography` (`分鏡/演出/巧思/細節`) | x | x | | x | x | x | | | | |  | series |
| `craft` (`巧思`) | | | | | | | x | | | |  | |
| `foreshadowing` | x | x | | x | x | x | x | | | |  | both |
| `symmetry` | x | x | | x | x | x | x | | | |  | both |
| `easter_eggs` (`彩蛋`; in 評論 for game) | x | x | x | x | x | x | x | x | x | |  | both |
| `music_status` (hidden; one row per song list, created with the anime) | x | | | | | | | | | |  | |
| `op`, `ed`, `insert_songs`, `ost` (`music_track`) | x | | | | | | | | | |  | |
| `op_ed_changes` | x | | | x | x | | | | | |  | |
| `extended_episodes` (`加長`) | x | | | x | x | | | | | |  | |
| `adaptation` | x (desc required) | x (desc required) | | x | x | | x (desc required) | | | |  | both |
| `h_comic_highlights` (`structured`, grouped by `female_characters`, KR entries only) | | | | | | | | | | x |  | |
| `h_game_highlights` (`structured`, grouped by `female_characters`, locator "Route / Scene", audio / H 演出形式 / art style selects) |  |  |  |  |  |  |  |  |  |  | x |  |

Movie and comic get only the shared sections, and H-Comic one of its own, `h_comic_highlights`, which a JP entry refuses (422) through the section's `owner_where`. H-Game takes game's sections less the ones that do not describe how it plays - 各章評論, 神場景, 新手, 小知識, 玩家術語, 世界觀 and 名言&梗 - with game's labels, placeholders and groups. It adds `h_game_highlights`: female and male characters, a locator labelled "Route / Scene", dialogue audio, H 演出形式 and art style (selects over the `h_game` columns' options), label, usefulness and description, with no `owner_where`. Game carries 42 of its own - `highlight_moments` plus the 介紹 (2), 攻略 (3), 養成&流派 (5), 物品 (3), 圖鑑&名詞 (4), 資源&工具 (2), 劇情列表&任務 (6), 世界觀 (6), NG 多周目 (5) and 待辦 (5) groups - beside the shared ones. The guide is five cards, each answering one question, rather than one card of twenty sections. It is also the one owner type that reads 解析 Analysis inside 評論 Reviews rather than in a card of its own (`groups_by_owner`), the one whose shared 介紹 Introduction opens a 介紹 card of its own above 評論, with 新手 Beginner and 玩法系統 Gameplay Systems beneath it (h-game alike, less 新手), and the one whose 待辦 buckets render inside the detail page's Progress slip rather than as a card. Its guide bookmarks are **`guide_resources`, in the 資源&工具 card immediately before Resources**; the site-wide `resources` section (shape `name_links`, `ALL_OWNERS`, its own card everywhere else) is a separate section games also inherit, and on a game and an h-game it is the last subsection of that same card. Two keys with two labels is deliberate, because two subsections called "Resources" in one card would be unreadable. Shapes, groups and validation: [systems/notes.md](systems/notes.md).
