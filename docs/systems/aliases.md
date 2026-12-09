# Aliases and source values

Last verified: 2026-12-09

Rules: [R8](../business-logic/R08-fixed-choices-and-options.md#adding-options-and-aliases); genre tags in Fill and Replace: [D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type).

## What this is for

The external sources name genres, themes, game modes and platforms in their
own words - MAL says `Fantasy`, TMDB says `Drama`, IGDB says
`Role-playing (RPG)` - and the vocabulary stores Chinese values (`奇幻`,
`劇情`, `角色扮演`). An **alias** is the row that says which vocabulary value
a source's word becomes. This page describes how a source's values are kept
per entry, how each one is resolved through the aliases for the entry's own
media type, what "pending" means, the Alias Review page and its three actions,
blocking a value per media type and the cleanup a block runs, how Fill and
Replace differ when they tag, how a tag remembers the alias that gave it, and
what travels through Backup and Pull.

The code lives in three places:

- `app/services/domain/aliases.py` - recording, resolution and tagging,
  called by every autofill that reads a source with genres or themes.
- `app/services/domain/alias_review.py` - the pending list and the three
  review actions.
- `app/routers/aliases.py` - the `/api/aliases` routes the review page and
  the alias editor call.

Why the source values are kept and why a tag records its alias, with the
alternatives that were rejected, is
[2026-12-02-source-values-and-tag-provenance.md](../notes/decisions/2026-12-02-source-values-and-tag-provenance.md).

## The tables

Every column is in [data-model.md](../data-model.md#vocabulary-and-configuration).

- **`source_value`** - one row per value a source returned for an entry:
  `media_id`, `media_type`, `source`, `kind`, `value`, `first_seen_at`,
  `last_seen_at`. Unique on `(media_id, source, kind, lower(btrim(value)))`.
- **`system_option_alias`** - one row per alias. A row with an `option_id` is
  a **mapped** alias: the source's value resolves to that option. A row with
  no option is a **block**: the value resolves to nothing. Its `source` is a
  source key or `all`, which names no source in particular
  ([Resolution](#resolution)). One mapped row per
  `(option, source, value ignoring case)` (`uq_system_option_alias_normalised`)
  and one block per `(source, value ignoring case)`
  (`uq_system_option_alias_blocked`).
- **`system_option_alias_type`** - the media types an alias row is limited
  to, mirroring `system_option_scope`. A row with none covers every type.
- **`media_tag.alias_id`** - the alias that put a tag on an entry; `NULL` is
  a tag set by hand (or one Pull wrote, see [Backup and Pull](#backup-and-pull)).

## Sources, kinds and the values they record

A **source value** is one string a source returned in one of four lists, its
**kind**: `genre`, `theme`, `mode` or `platform`
(`SOURCE_VALUE_KINDS` in `app/utils/source_fields.py`). The three sources and
what each records (`ALIAS_SOURCES`):

| Source key | Read by | Types | Kinds and the source's fields |
| --- | --- | --- | --- |
| `mal` | `_record_mal_values` in `autofill_anime_from_mal`, `autofill_anime_movie_from_mal`, `autofill_manga_from_mal`, `autofill_book_from_mal` | anime, anime movie, manga, book | `genre` from Tenrai's `genres[].name` and `explicit_genres[].name`; `theme` from `themes[].name` (`map_tenrai_source_values` in `app/utils/tenrai_utils.py`). `demographics` (Shounen, Seinen, ...) is not read: it says who a work is marketed to, not what it is. |
| `tmdb` | `_record_tmdb_values` in `autofill_movie_from_imdb` and `_autofill_season_entry` (TV show, cartoon) | movie, TV show, cartoon | `genre` from TMDB's `genres[].name` - the movie's, the show's, or for an episode its show's (`_show.genres`) (`map_tmdb_source_values` in `app/utils/tmdb_utils.py`). TMDB has no themes. |
| `igdb` | `autofill_game_from_igdb` | game | `genre`, `theme`, `mode`, `platform` from IGDB's `genres`, `themes`, `game_modes` and `platforms` names, as `map_igdb_to_game_data` maps them. |

No other source feeds aliases. Comic Vine's volume record carries no genre
field; Open Library's `subjects` are free-form subject headings rather than
genres; Steam's genres and categories are left to IGDB, which owns the game
vocabulary; AniList's genres are not read; DLsite only serves h-game.

`record_source_values(db, entry, media_type, source, values_by_kind,
additive=...)` does, for every value of every kind:

1. **Skips** a blank value, and a second spelling of a value it has already
   seen in the same kind of the same fetch (`Action` and ` action ` are one).
2. **Records** it: the `source_value` row for `(entry, source, kind, value
   ignoring case)` is created with `first_seen_at` and `last_seen_at` set to
   now, or, when it exists, has `last_seen_at` moved to now. The stored
   spelling is the first one recorded. A value a later fetch no longer
   returns is kept until its media entry's values are cleared
   ([Settled values are cleared](#settled-values-are-cleared)).
3. **Resolves** it for the entry's media type (below).
4. **Tags** what it resolved to, under the Fill or Replace rule (below).

A value that resolves to nothing and is not blocked is logged at info level
and left pending. No option is ever created from a source value, and nothing
is stored raw.

**Gated types record nothing.** For an h-comic, h-game or hentai entry
(`gated_types()` in `app/services/rbac/gated_types.py`) the function returns
before it writes anything: no source value is recorded and no tag is added.
A gated type's vocabularies are hand-entered. So hentai and h-comic, which
read Tenrai like anime and manga, record none of MAL's genres, and an h-game's
IGDB fetch records none of IGDB's. Without a database session (the pure
mapping tests call the autofills without one) it does nothing either.

## Resolution

`resolve_source_value(db, source, kind, value, media_type)` reads every alias
row of `source` and of `all` whose value matches `value` ignoring case and
surrounding spaces (`SystemOptionAlias.value_matches`, which uses the
`lower(btrim(value))` indexes), keeps those covering the entry's media type -
it is among their types, or they have none - and `resolve_rows` decides:

1. **The source's own rows come first.** When any row of `source` - mapped or
   a block - covers the type, those rows are the whole answer and the `all`
   rows are not read. Only where the source has no row for the type do the
   `all` rows apply. So `Action` aliased to `動作` for All and to `冒險` for
   MAL resolves to `冒險` on a MAL value and to `動作` on a TMDB one, and a MAL
   block on anime outranks an All alias there, as a MAL alias on anime
   outranks an All block.
2. **A block wins.** If a block is among the rows that apply, the value is
   **blocked**: it becomes nothing, and it is not pending.
3. **Otherwise every mapped row** that applies contributes its option,
   kept only when
   - the option's category is one the kind may land in
     (`alias_categories_for_kind`): a `mode` lands only in Game Mode and a
     `platform` only in Game Platform; a `genre` or a `theme` may land in any
     other alias category - Game Genre, Game Theme, Genre Main, Genre Sub or
     Label; and
   - the entry's type has a tag field for that category (`alias_fields`, read
     off `TAG_FIELDS`). Game Genre is game's alone, so an anime value aliased
     into Game Genre resolves to nothing on an anime.
4. **None left is pending.**

Several options may come back for one value - IGDB's `PlayStation 4` is an
alias of both the PlayStation family and the PS4 console - and several values
may reach one option; tagging adds each option once.

Why All exists and why the source's own rows outrank it, with the
alternatives that were rejected, is
[2026-12-03-alias-source-all.md](../notes/decisions/2026-12-03-alias-source-all.md).

The categories that may carry aliases at all are `ALIAS_CATEGORIES`: Game
Genre, Game Theme, Game Mode, Game Platform, Genre Main, Genre Sub and Label.
Every other category refuses an alias with a 422, because nothing would ever
ask for it.

### Sources and media types by category

Each alias category takes its own sources (`ALIAS_CATEGORY_SOURCES` in
`app/utils/source_fields.py`) and media types (`alias_media_types`, the
ungated types with a field of the category). The option form, the Alias tab
and the review page's Map and New option all refuse anything else with a 422
naming the category, what it takes and what was sent
(`alias_rule_errors`):

| Category | Sources | Media types |
| --- | --- | --- |
| Genre Main, Genre Sub | All (the default), MAL, TMDB | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic |
| Label | All (the default), IGDB, MAL, TMDB | those eight and game |
| Game Genre, Game Theme, Game Mode, Game Platform | IGDB | game alone: the editor offers no choice |

An alias limited to no type covers every type the category is on. A block
belongs to no category, so it may name any source, All included, and any
ungated type.

**One value in another field for one type.** There is no per-type routing of
fields. When MAL's `Fantasy` should be `奇幻` in Genre Main on most types and
in Genre Sub on one, that is two options - `奇幻` in Genre Main and `奇幻` in
Genre Sub - and two aliases, the Genre Sub one limited to its type and the
Genre Main one limited to the others. Each resolves on its own types only.

## Tagging: Fill and Replace

The resolved options are tagged into the entry's field for each option's
category, by `add_alias_tags`, which adds an option after what the field
holds, never removes a tag, and records the alias that gave it in
`media_tag.alias_id`. Which fields take them depends on the run:

- **Fill** (`additive=False`; the specs' `fill` functions pass
  `additive_tags=False`): a field that already holds **any** tag is left
  alone, and a blank field takes every option this fetch resolved into it.
  Blankness is read before the fetch writes anything, so a MAL genre and a MAL
  theme that both resolve into Genre Main both land in a blank Genre Main.
- **Replace** - the bulk Replace, the detail page's Autofill button, the Add
  page's save and Save & Replace (`additive=True`, every autofill's default):
  each resolved option is added to its field beside what is there. Nothing is
  ever removed, so a tag set by hand stays.

Game Platform keeps its family rule: the field is rewritten through
`replace_tags`, which adds a console's family whenever the console is there.

**Fill asks for genres only where there are none.** Fill selects a media
entry that has something to fill (`fill_eligible`). One without genres counts
as having something to fill: anime, anime movie and manga with a `mal_id`, a
MAL-linked book, a movie, TV show or cartoon with an `imdb_id`, and a game with
an `igdb_id` are selected while `needs_source_values(db, media_id, media_type,
source)` holds, and TMDB is asked for a movie, TV show or cartoon in the same
case even when its columns are complete. It holds when

1. **every field source values fill is empty** (`source_value_fields`): Genre
   Main, Genre Sub and Label, or on a game Game Genre, Game Theme, Game Mode
   and Game Platform - a game's Label is hand-set and does not count. A tag
   in any of them, set by hand or by an alias, means the media entry has its
   genres; **and**
2. **no value of the source is recorded** for it. A recorded value means the
   source has been asked and something waits on review.

Otherwise the media entry falls back to the ordinary column checks. Fill keeps
its per-type column checks as they are; only this clause reads the tags.

### Settled values are cleared

Before it selects, Fill deletes the source values of every media entry of the
type none of whose values is pending any more - each one mapped or blocked for
its type (`clear_settled_source_values`, called by `run_fill`). A media entry
with one value still pending keeps every value, and stays out of Fill until it
is settled. Clearing at Fill rather than in each review action is deliberate:
a value can be settled from the review page, the option form, the Alias tab, a
Pull or a data migration, and Fill is the one reader the rows' presence
matters to, so clearing just before it selects sees every one of them with a
single call.

So the ordinary course is two Fills. The first records a media entry's values
and tags its blank fields with what already resolves; the owner settles the
rest on the Alias Review page, whose Map tags the media entries at once; the
next Fill clears the settled rows and skips the media entry, whose fields now
hold its genres. Two consequences are accepted:

- a media entry whose source returns no genre, or only blocked ones, keeps
  nothing and has empty fields, so it is asked again on every Fill;
- a value remapped or unblocked after its media entry was cleared reaches
  that media entry only through Replace, which records and resolves again.

**The backfill is Fill.** Fill tags only blank fields; Replace would add the
resolved options to fields an editor has already filled. The reviewed MAL and
TMDB aliases themselves are data, set up by revision `a1l2iasetup3`, which
tags the media entries that had recorded them as Map does
([options.md](../options.md#tier-2-system-options)).

## Pending

A recorded source value is **pending** on its entry's type when no block
covers the type and no mapped alias resolves it into a field the type has -
exactly when `resolve_rows` returns nothing. Pending is not stored anywhere:
mapping, blocking or editing an alias changes what is pending at once.

`pending_groups(db)` lists every pending value, one group per `(source, kind,
value ignoring case)`, each with

- `value` - the most common recorded spelling;
- `entry_count` and `entries` - the entries the value is pending on, each with
  its type, display name and detail-page path. A value mapped on manga and
  recorded on an anime and a manga lists only the anime;
- `media_types` - those entries' types;
- `blocked_types` - the types the value is already blocked on, which a Map
  has to leave out;
- `last_seen_at` - the latest fetch that returned it.

Groups are ordered by source, kind, then most entries first. A gated type
never appears: none is recorded. `pending_count(db)` is the number of groups,
which the navigation's badge shows.

## The Alias Review page

`/alias-review` (`frontend/src/pages/admin/AliasReview.jsx`), listed under the
**System** tab with the pending count as a badge on the row and on the tab.
It asks `manage.options`, as `/api/aliases` does: super and the admin hold
it. The page lists the pending values in one table per source and kind (`MAL
genre`, `MAL theme`, `TMDB genre`, `IGDB genre`, ...), each row with the
value, how many entries it was seen on (opening into links to them), their
types and when it was last seen.

Every row offers three actions. Each opens a form; **Preview** asks the server
what the action would change (the same request with `preview: true`, which
writes nothing) and shows it; the second confirm carries it out.

### Map

Alias the value to one or more **existing** options of one category
(`map_value`). The form offers the categories the value's kind may land in
and its source may alias into, starting at Genre Main for a MAL or TMDB value
and at Game Genre or Game Theme for a game's, and the media types the alias
covers - the category's, none selected being every one, the default unless
the value is blocked somewhere, when it starts at the types it is pending on.
A game category's alias has no type to choose. The form's **Source** starts
at All wherever the category takes it, and offers the value's own source
beside it where the category takes that: Genre Main and Genre Sub offer All
and the MAL or TMDB value's source, Label offers All and the value's source,
and a game category offers IGDB alone. An `all` alias tags the media entries
that recorded the value under any source, except one whose own source has a
row of the value covering its type; an alias of the value's own source tags
only the media entries that source recorded it on.

- **Refused** (422) when an option's category is not one the kind may land
  in, when the category does not take the source or a chosen type
  ([Sources and media types by category](#sources-and-media-types-by-category)),
  or when the alias would cover a type the value is blocked on - a value
  cannot be blocked and mapped on one type.
- **Aliases**: each option gets an alias of `(source, value)` limited to the
  chosen types. An option that already has that alias keeps it and gains the
  types; one already covering every type stays so.
- **Scopes**: an option whose scope names some types but not the type of an
  entry it is about to tag gains that type, so the value is offered on the
  entry's type from then on. The preview lists every addition. An option with
  no scope rows is offered everywhere already and gains none.
- **Tags**: every entry that recorded the value - in a kind allowed into the
  option's category, of a covered type that has a field for it - is tagged
  with the option, beside what it holds (the Replace rule: the review is a
  decision, and a hand-set tag is never touched). The preview counts the
  tags it adds and the entries.

### New option

Create a value in a chosen category and map to it (`new_option`). The form
starts the value at the source's spelling and the source at All where the
category takes it, as Map's does. The option is created scoped to
the types of the recorded entries it will tag, then everything Map does
follows. Refused when the category already holds a value of that spelling,
ignoring case (Map is the action for that), when the category may not take
the kind, the source or a chosen type, or carries no aliases, and on a blocked
type as Map is.

### Block

Make the value nothing on the chosen media types (`block_value`), whatever
kind it comes as - a block is per `(source, value)`, not per kind. At least
one type is required; the form starts at the types the value is pending on.
A blocked value is dropped by every later fetch on those types and is no
longer pending there. It may still be mapped on other types. A block of
`all` blocks the value for every source that has no row of its own for it on
the type; its cleanup reaches the tags the value's All aliases gave.

Blocking runs its **cleanup** in the same request, in this order:

1. **Tags** - every tag a mapped alias of the value gave
   (`media_tag.alias_id` naming one of the value's aliases) to an entry of a
   blocked type is removed. A tag set by hand carries no alias and is never
   removed, even when it is the same option. The preview counts the tags and
   entries.
2. **Aliases** - every mapped alias of the value stops covering the blocked
   types: one covering every type is limited to every other ungated type, one
   limited to some has the blocked ones taken off, and one left covering
   nothing is deleted. The preview lists each change.
3. **The block** - the value's block row is created, or gains the types.

**Unblock** (`unblock_value`) takes types off a block; the row goes when none
is left. The value is pending again on those types wherever no alias maps it.
Nothing is tagged until it is mapped.

## The alias editor and the listing

- **Add / Modify → System → Alias** (`forms/AliasTab.jsx`): pick a value of
  an alias category and edit its aliases, each a source, the source's
  spelling and the media types it is limited to (`forms/AliasPicker.jsx`; no
  type chosen reads *every type*). The picker offers the category's sources
  and types alone, a new row starting at the first source - All, or IGDB on
  a game category, which shows no type chips. A stored source the category
  no longer takes still shows, and saving it is refused. The save is the option's own `PUT`, which
  keeps the alias rows that stay - matched by source and value ignoring case
  - so the tags they gave keep their provenance. An alias on a type its value
  is blocked on is refused with a 422 naming the value and the types. Below
  it, **Blocked values** (`forms/BlockedAliases.jsx`, loaded when opened)
  lists every block with its types - each type a button that unblocks it -
  and blocks a value, of one source or of All, through the same preview and
  confirm as the review page.
- **Option forms** (Add and Modify → Options / Tags): the same alias
  picker, with the same sources and type chips by category, appears for every
  value of an alias category, Genre Main, Genre Sub and Label included.
- **Alias Conversion** (`/aliases`, `pages/admin/Aliases.jsx`), read-only:
  every value of each aliased category per source, each conversion with the
  types it covers (*every type* when it is not limited), and a **Blocked**
  table of every block with the types it is blocked on.

## Provenance

`media_tag.alias_id` names the alias that added the tag; `NULL` is a tag that
no alias gave. It is what lets a block remove exactly the tags its value gave
and never one an editor chose. It is kept through every rewrite of a field:
`replace_tags` - the write path for the forms, the sibling copy and Pull -
reads the field's alias ids before it rewrites the field and gives each
option that stays its old id back. An alias deleted for any reason sets its
tags' `alias_id` to `NULL` (`ON DELETE SET NULL`), so they read as hand-set
from then on.

## Backup and Pull

- **`System Option Alias`** carries a block as a row with a blank
  `option_id`, and every row's types as a `media_types` cell holding a JSON
  list (`[]` for every type). Pull matches a row by its option, source and
  value ignoring case - a block's blank option matching the local block - and
  then makes the row's types exactly the cell's (`replace_alias_types`). A
  sheet without the column leaves the types as they are.
- **`Source Value`** is a tab of its own, after every entry tab, citing the
  entry by `media_id` (the same in every database). Its integer `id` is
  minted per database, so Pull matches a row by `(media_id, source, kind,
  value ignoring case)`. It is a child of every entry area in an area Pull.
- **`media_tag.alias_id` does not travel.** Tags travel as values in the
  entry tabs' tag cells; Pull writes them through `replace_tags`, which keeps
  the alias ids of the tags the local database already had and writes the
  rest as hand-set. On a database built by Pull alone, a later block removes
  no tag a value gave before the Pull; the tags stay until removed by hand.
