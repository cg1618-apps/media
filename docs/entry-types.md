# Entry types and grouping tiers

Last verified: 2026-12-16

## Pages

| Page | Holds |
|---|---|
| [Entry types: per type](entry-types/per-type.md) | H-Comic, H-Game, book units, which counter a book shows, volume-only types |
| [Entry types: capability matrix](entry-types/capabilities.md) | status, names, progress, pages, plan-next, pipelines, duplicates |
| [Entry types: notes sections](entry-types/note-sections.md) | which sections each type has |

## What this is for

Everything in the tracker is either a **media entry** (one anime season, one movie, one comic run...) or a **grouping tier** that holds media entries together. Column-by-column table schemas live in [data-model.md](data-model.md); derivation and checking rules live in [business-logic/](business-logic/README.md).

## The grouping tiers

The hierarchy is `Collection → Franchise → Series → entry`. Only Franchise is (nearly) mandatory; the other two are optional.

| Tier | Table | What it is for | Type? | Parent | Detail route |
|---|---|---|---|---|---|
| Collection | `collection` | Optional umbrella over several *distinct* franchises that share an IP or creator (the model docstring's examples: "Marvel" over MCU / X-Men / Spider-Man, "Type-Moon" over Fate/stay night / Tsukihime / Kara no Kyoukai). No derivation and no stats; Find Duplicates flags two collections sharing a name. Entries never point at a collection directly — only through `Franchise.collection_id`. | no | — | `/collection/:system_id` |
| Franchise | `franchise` | "Top-level media franchise entity. Groups related series and individual entries." Every entry resolves to a franchise; if a form or sheet row names one that does not exist, it is **auto-created** (see below). | `franchise_type` | `collection_id` (nullable, `ON DELETE SET NULL`) | `/franchise/:system_id` |
| Series | `series` | "Intermediate grouping layer. Links individual entries to a parent Franchise." A series has **no type** and **no `collection_id`**. It always names its franchise, by id ([R01](business-logic/R01-catalogue-structure.md#which-series-an-entry-is-saved-into)). `anime_movies` has no `series_id` column at all. | no | `franchise_id` | `/series/:system_id` (no library page) |

Library pages exist for collection (`/library/collection`) and franchise (`/library/franchise`); series has none.

### `franchise_type` values

Two lists exist on purpose (see the comment above `FRANCHISE_TYPES` in `app/utils/constants.py`):

| Where | Values |
|---|---|
| `FranchiseType` enum (backend logic, auto-creation) | `"Movie"`, `"TV"`, `"Cartoon"`, `"Comic"`, `"Anime"`, `"Anime Movie"`, `"Manga"`, `"Book"`, `"Game"`, `"H-Comic"`, `"Hentai"`, `"H-Game"` |
| `FRANCHISE_TYPES` tuple (what `/api/constants` serves to the dropdown) | `"Anime"`, `"Manga"`, `"Anime Movie"`, `"TV"`, `"Movie"`, `"Cartoon"`, `"Comic"`, `"Book"`, `"Game"`, `"H-Comic"`, `"Hentai"`, `"H-Game"` |

A franchise may carry a comma-separated list of types; duplicate detection buckets it under each one. Anime franchises are `"Anime"` and manga franchises `"Manga"`, matching the media types; a franchise holding both carries both. The two together are the **AniManga** group (`ANIMANGA_FRANCHISE_TYPES` in `frontend/src/config/fieldOptions.js`), which the statistics and the favourite AniManga franchises grid count as one; it is not a franchise type. `"ACG"` is not a franchise type either: Pull splits one restored from an older sheet into `"Anime"` and/or `"Manga"` by what the franchise holds (`acg_replacement`, `app/services/domain/hierarchy.py`; [D6](business-logic/D6-google-sheet.md#pull-all-google-sheet--database-every-tab)).

#### Franchise families (`FRANCHISE_FAMILY_FOR_TYPE`, `app/utils/constants.py`)

Franchise types fall into **families**: `H-Comic`, `Hentai` and `H-Game` are
the `restricted` family (`RESTRICTED_FAMILY`), and every type the map does not
list is `mainstream`. An untyped franchise is mainstream. Rules:
[R01](business-logic/R01-catalogue-structure.md#franchise-type-field). Families
are kept apart in both directions:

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
| `"anime-movie"` | `FranchiseType.ANIME_MOVIE` (`"Anime Movie"`) |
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

**Every media entry belongs to a franchise** ([R01](business-logic/R01-catalogue-structure.md#which-franchise-an-entry-is-saved-into)). A media entry's Add (`POST`) and Modify (`PUT`) name it by id and answer 422 ("Franchise is required.") when none is sent, on every type. The name search above serves Pull, which runs it for every entry-tab row, and a `PATCH` whose body names `franchise_id`. `media.franchise_id` is `ON DELETE SET NULL`, so an entry whose franchise is deleted without cascading is kept with no franchise; the Media Entries and Series Without a Franchise check (`GET /api/data-control/check/without-franchise`, [D2](business-logic/D2-will-create-reviewable-results.md#entries-and-series-without-a-franchise)) lists them.

## The twelve media types

Media-type keys are the hyphenated values in `MEDIA_TABLES` (`app/utils/media_resolver.py`); they are what `plan_next`, `media_relation`, `order_item`, `note`, `quote` and `meme` store as a discriminator. Router/registry names use underscores (`anime_movie`, `tv_show`).

| Key | Table | Model docstring / purpose |
|---|---|---|
| `anime` | `anime` | One Japanese animation entry per season/cour or per OVA/special/movie-format release. `airing_type` is one of `"TV"`, `"ONA"`, `"OVA"`, `"OAD"`, `"Special"`, `"Movie"` (enum) — the dropdown adds `"Other"`. `is_remake` is a boolean, `false` by default, a column beside `is_main` and never empty. |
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

Rules: [R05](business-logic/R05-names-shown.md#names-required). The columns stay nullable and the database has no CHECK; the rule is enforced in code. `POST`, `PUT` and `PATCH` on every type answer **422** ("A Movie entry needs at least one name.", "An H-Comic entry ...") for a write whose result has no name, checked once for all twelve by the router factory (`_check_names`); Pull skips and reports an entry-tab row with no name; and the `media` sync's flush hook raises for a nameless entry written any other way. Modify checks the same columns before sending; the Add page keeps each tab's own, stricter required name (CN or EN on most types). `media.display_name` is therefore always a real name, with no placeholder.
